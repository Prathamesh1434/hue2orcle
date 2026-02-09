import pandas as pd
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.exc import SQLAlchemyError
import logging
from typing import List, Dict, Any, Generator

class OracleConnector:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger("DataTransferUtility.Oracle")
        self.engine = None

    def connect(self):
        """Establishes connection to Oracle database."""
        try:
            user = self.config['user']
            password = self.config['password']
            host = self.config['host']
            port = self.config['port']
            service = self.config['service']

            # Construct connection string for oracledb via SQLAlchemy
            # Format: oracle+oracledb://user:password@host:port/?service_name=service
            dsn = f"{host}:{port}/?service_name={service}"
            connection_url = f"oracle+oracledb://{user}:{password}@{dsn}"

            self.engine = create_engine(connection_url)
            # Test connection
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1 FROM DUAL"))
            self.logger.info("Successfully connected to Oracle.")
        except Exception as e:
            self.logger.error(f"Failed to connect to Oracle: {e}")
            raise

    def close(self):
        if self.engine:
            self.engine.dispose()

    def table_exists(self, schema: str, table: str) -> bool:
        """Checks if a table exists in the given schema."""
        try:
            # SQLAlchemy inspect is safer/generic, but might be slow for huge schemas.
            # Using direct query for performance on Oracle.
            query = text("""
                SELECT 1 FROM all_tables
                WHERE owner = :schema AND table_name = :table
            """)
            with self.engine.connect() as conn:
                result = conn.execute(query, {'schema': schema.upper(), 'table': table.upper()}).fetchone()
            return result is not None
        except SQLAlchemyError as e:
            self.logger.error(f"Error checking if table exists: {e}")
            raise

    def read_schema(self, schema: str, table: str) -> List[Dict[str, Any]]:
        """Reads schema information for a table."""
        try:
            query = text("""
                SELECT column_name, data_type, data_length, data_precision, data_scale
                FROM all_tab_columns
                WHERE owner = :schema AND table_name = :table
                ORDER BY column_id
            """)
            with self.engine.connect() as conn:
                result = conn.execute(query, {'schema': schema.upper(), 'table': table.upper()})
                columns = []
                for row in result:
                    # Access by index or name. SQLAlchemy rows are somewhat named tuples.
                    columns.append({
                        'name': row[0],
                        'type': row[1],
                        'length': row[2],
                        'precision': row[3],
                        'scale': row[4]
                    })
            return columns
        except SQLAlchemyError as e:
            self.logger.error(f"Error reading schema: {e}")
            raise

    def read_data(self, schema: str, table: str, batch_size: int = 50000, columns: List[str] = None) -> Generator[pd.DataFrame, None, None]:
        """Reads data from the table in batches."""
        try:
            col_str = "*"
            if columns:
                col_str = ", ".join(columns)

            query = f"SELECT {col_str} FROM {schema}.{table}"

            # Use pandas read_sql with chunksize
            # We need to use execution_options to ensure stream_results is True for large tables if supported,
            # but standard read_sql with chunksize usually handles cursor fetching.
            for chunk in pd.read_sql(query, self.engine, chunksize=batch_size):
                yield chunk
        except Exception as e:
            self.logger.error(f"Error reading data: {e}")
            raise

    def create_table(self, schema: str, table: str, ddl: str):
        """Creates a table using the provided DDL."""
        try:
            with self.engine.connect() as conn:
                conn.execute(text(ddl))
                # Commit is sometimes auto or manual depending on driver, but DDL is usually auto-commit in Oracle.
                # However, sqlalchemy requires commit() for transaction block if not autocommit.
                conn.commit()
            self.logger.info(f"Table {schema}.{table} created successfully.")
        except SQLAlchemyError as e:
            self.logger.error(f"Error creating table: {e}")
            raise

    def write_data(self, df: pd.DataFrame, schema: str, table: str, mode: str = 'append'):
        """Writes a pandas DataFrame to Oracle."""
        try:
            # 'replace' in pandas drops the table, which we might not want if we just created it with specific types.
            # Usually we use 'append'.
            # Note: to_sql might be slow for Oracle. cx_Oracle has bulk insert.
            # For simplicity/robustness using pandas to_sql with method='multi' or None (default).
            # fast_executemany is recommended for cx_Oracle.

            # Using method=None (default) uses executemany.
            # To enable fast_executemany via pandas/sqlalchemy, we might need a custom method or engine config.
            # But let's stick to standard to_sql for now, or use 'multi' for small batches.
            # Given batch_size is 50000, 'multi' might blow up SQL length limits.
            # 'None' is safer but slower.
            # Optimizing:
            # if_exists='append'

            # Check schema param
            df.to_sql(name=table.lower(), con=self.engine, schema=schema.upper(), if_exists='append', index=False, chunksize=1000)
            # chunksize here is for insert batching within pandas

            self.logger.info(f"Wrote {len(df)} rows to {schema}.{table}")
        except Exception as e:
            self.logger.error(f"Error writing data to Oracle: {e}")
            raise
