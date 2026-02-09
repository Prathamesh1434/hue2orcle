import pandas as pd
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.exc import SQLAlchemyError
import logging
from typing import List, Dict, Any, Generator

class HiveConnector:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger("DataTransferUtility.Hive")
        self.engine = None

    def connect(self):
        """Establishes connection to Hive."""
        try:
            user = self.config.get('user')
            password = self.config.get('password')
            host = self.config.get('host')
            port = self.config.get('port')
            database = self.config.get('database', 'default')
            auth = self.config.get('auth', 'NOSASL').upper()

            # Connection string format for PyHive
            # hive://user:password@host:port/database?auth=...
            # Note: password might be optional for NOSASL

            conn_str = f"hive://{user}"
            if password:
                conn_str += f":{password}"
            conn_str += f"@{host}:{port}/{database}"

            connect_args = {'auth': auth}

            self.engine = create_engine(conn_str, connect_args=connect_args)

            # Test connection
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            self.logger.info("Successfully connected to Hive.")
        except Exception as e:
            self.logger.error(f"Failed to connect to Hive: {e}")
            raise

    def close(self):
        if self.engine:
            self.engine.dispose()

    def table_exists(self, schema: str, table: str) -> bool:
        """Checks if a table exists in the given schema."""
        try:
            # Hive: SHOW TABLES LIKE 'table'
            # Note: schema handling in Hive is essentially database handling.
            query = f"SHOW TABLES IN {schema} LIKE '{table}'"
            with self.engine.connect() as conn:
                result = conn.execute(text(query)).fetchall()
            return len(result) > 0
        except SQLAlchemyError as e:
            # If schema (database) doesn't exist, this might fail
            self.logger.error(f"Error checking if table exists: {e}")
            return False

    def read_schema(self, schema: str, table: str) -> List[Dict[str, Any]]:
        """Reads schema information for a table."""
        try:
            # Use DESCRIBE
            query = f"DESCRIBE {schema}.{table}"
            with self.engine.connect() as conn:
                result = conn.execute(text(query)).fetchall()

            columns = []
            for row in result:
                # result format: col_name, data_type, comment
                col_name = row[0]
                data_type = row[1]
                if not col_name or col_name.startswith('#'):
                     continue
                columns.append({
                    'name': col_name.strip(),
                    'type': data_type.strip(),
                    # Length/Precision parsing from type string if needed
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
            self.logger.info(f"Table {schema}.{table} created successfully.")
        except SQLAlchemyError as e:
            self.logger.error(f"Error creating table: {e}")
            raise

    def write_data(self, df: pd.DataFrame, schema: str, table: str, mode: str = 'append'):
        """Writes a pandas DataFrame to Hive."""
        try:
            # Hive INSERTs are slow.
            # method='multi' creates INSERT INTO table VALUES (...), (...)
            # This is the best we can do without direct HDFS access.

            # Using smaller chunksize to avoid extremely long INSERT statements
            df.to_sql(name=table, con=self.engine, schema=schema, if_exists='append', index=False, method='multi', chunksize=500)

            self.logger.info(f"Wrote {len(df)} rows to {schema}.{table}")
        except Exception as e:
            self.logger.error(f"Error writing data to Hive: {e}")
            raise
