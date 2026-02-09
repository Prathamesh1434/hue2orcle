import uuid
import datetime
import pandas as pd
import logging
from typing import Any

logger = logging.getLogger("DataTransferUtility.Audit")

class AuditLogger:
    def __init__(self, connector: Any):
        """
        Initializes the AuditLogger.
        :param connector: An instance of OracleConnector or HiveConnector where the audit table resides.
        """
        self.connector = connector
        self.job_id = str(uuid.uuid4())
        self.table_name = "transfer_audit_log"

    def log_run(self, source_info: dict, target_info: dict, status: str, rows_copied: int, duration: float, error_message: str = None):
        """
        Logs the transfer run details to the audit table.
        """
        try:
            timestamp = datetime.datetime.now()

            audit_data = {
                'job_id': [self.job_id],
                'run_timestamp': [timestamp],
                'source_system': [source_info.get('system')],
                'source_env': [source_info.get('environment')],
                'source_table': [source_info.get('table')],
                'target_system': [target_info.get('system')],
                'target_env': [target_info.get('environment')],
                'target_table': [target_info.get('table')],
                'rows_copied': [rows_copied],
                'status': [status],
                'duration_seconds': [round(duration, 2)],
                'error_message': [str(error_message)[:4000] if error_message else None]
            }

            df = pd.DataFrame(audit_data)

            # Use the connector's write_data method
            # We assume the audit table exists in the schema configured in the connector or default schema
            # For Oracle, schema is user usually. For Hive, database.
            # We'll try to write to the table directly.
            # If schema is needed, we might need to know it.
            # Assuming 'transfer_audit_log' is in the default schema of the connector user.

            # If the connector requires schema, we might have an issue.
            # Let's try to pass 'None' or empty string as schema if allowed, or use user from config.

            schema = self.connector.config.get('user') if hasattr(self.connector, 'config') and 'user' in self.connector.config else None
            if hasattr(self.connector, 'config') and 'database' in self.connector.config:
                 schema = self.connector.config['database']

            # Use 'append' mode
            self.connector.write_data(df, schema, self.table_name, mode='append')

            logger.info(f"Audit log written with Job ID: {self.job_id}")

        except Exception as e:
            logger.error(f"Failed to write audit log: {e}")
            # Do not raise exception to avoid masking the actual job status if it succeeded but audit failed
