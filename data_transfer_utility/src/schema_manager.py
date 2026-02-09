import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger("DataTransferUtility.SchemaManager")

class SchemaManager:
    def __init__(self, source_system: str, target_system: str):
        self.source_system = source_system.lower()
        self.target_system = target_system.lower()

    def generate_create_table_ddl(self, source_columns: List[Dict[str, Any]], target_schema: str, target_table: str, pii_columns: Optional[List[str]] = None) -> str:
        """Generates a CREATE TABLE statement for the target system based on source columns."""
        if pii_columns is None:
            pii_columns = []

        pii_columns_lower = [c.lower() for c in pii_columns]

        column_defs = []
        for col in source_columns:
            col_name = col['name']
            is_pii = col_name.lower() in pii_columns_lower

            target_type = self._map_type(col, is_pii)

            # Simple sanitization of column name
            safe_col_name = f'"{col_name}"' if self.target_system == 'oracle' else f"`{col_name}`"

            column_defs.append(f"{safe_col_name} {target_type}")

        columns_sql = ",\n    ".join(column_defs)

        if self.target_system == 'oracle':
            ddl = f'CREATE TABLE {target_schema}.{target_table} (\n    {columns_sql}\n)'
        elif self.target_system == 'hive':
            ddl = f"CREATE TABLE IF NOT EXISTS {target_schema}.{target_table} (\n    {columns_sql}\n) STORED AS PARQUET"
        else:
            raise ValueError(f"Unsupported target system: {self.target_system}")

        return ddl

    def _map_type(self, col: Dict[str, Any], is_pii: bool = False) -> str:
        """Maps data types from source to target."""
        source_type = str(col['type']).upper()

        # If column is PII, it will be masked with 'XXXXX', so force string type
        if is_pii:
            if self.target_system == 'oracle':
                return 'VARCHAR2(255)'
            elif self.target_system == 'hive':
                return 'STRING'

        if self.source_system == 'oracle' and self.target_system == 'hive':
            # Oracle -> Hive
            if 'CHAR' in source_type: # CHAR, VARCHAR2, NCHAR, NVARCHAR2
                return 'STRING'
            elif 'NUMBER' in source_type or 'FLOAT' in source_type:
                if col.get('scale') == 0:
                     return 'BIGINT'
                return 'DOUBLE'
            elif 'DATE' in source_type or 'TIMESTAMP' in source_type:
                return 'TIMESTAMP'
            elif 'CLOB' in source_type:
                return 'STRING'
            else:
                return 'STRING'

        elif self.source_system == 'hive' and self.target_system == 'oracle':
            # Hive -> Oracle
            if 'STRING' in source_type or 'VARCHAR' in source_type:
                return 'VARCHAR2(4000)'
            elif 'INT' in source_type or 'BIGINT' in source_type or 'SMALLINT' in source_type:
                return 'NUMBER'
            elif 'DOUBLE' in source_type or 'FLOAT' in source_type or 'DECIMAL' in source_type:
                return 'NUMBER'
            elif 'TIMESTAMP' in source_type:
                return 'TIMESTAMP'
            elif 'DATE' in source_type:
                return 'DATE'
            elif 'BOOLEAN' in source_type:
                return 'NUMBER(1)'
            else:
                return 'VARCHAR2(4000)'

        # Default for same system or unknown
        return source_type
