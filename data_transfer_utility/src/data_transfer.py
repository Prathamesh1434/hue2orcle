import time
import logging
from typing import Dict, Any, Optional

from .oracle_connector import OracleConnector
from .hive_connector import HiveConnector
from .schema_manager import SchemaManager
from .masking import DataMasker
from .audit_logger import AuditLogger

logger = logging.getLogger("DataTransferUtility.Engine")

class DataTransferEngine:
    def __init__(self, job_config: Dict[str, Any], connections_config: Dict[str, Any]):
        self.job_config = job_config
        self.connections_config = connections_config

        # Initialize Connectors
        self.source_connector = self._get_connector(job_config['source'])
        self.target_connector = self._get_connector(job_config['target'])

        # Initialize Components
        self.schema_manager = SchemaManager(
            job_config['source']['system'],
            job_config['target']['system']
        )
        self.masker = DataMasker(job_config.get('pii_columns'))

        # Setup Audit Logger
        # Strategy: Use target connector for audit logs by default, unless 'audit' is defined in connections
        # For simplicity in this implementation, we use the target connector.
        # In a real scenario, this would likely be a separate dedicated connection.
        self.audit_logger = AuditLogger(self.target_connector)

    def _get_connector(self, config: Dict[str, Any]):
        system = config['system'].lower()
        env = config['environment']

        if system not in self.connections_config:
            raise ValueError(f"System '{system}' not found in connections configuration.")

        if env not in self.connections_config[system]:
            raise ValueError(f"Environment '{env}' for system '{system}' not found in connections configuration.")

        conn_config = self.connections_config[system][env]

        if system == 'oracle':
            return OracleConnector(conn_config)
        elif system == 'hive':
            return HiveConnector(conn_config)
        else:
            raise ValueError(f"Unsupported system: {system}")

    def run(self):
        """Executes the data transfer job."""
        start_time = time.time()
        rows_copied = 0
        status = "FAILED"
        error_message = None

        source_schema = self.job_config['source'].get('schema') or self.job_config['source'].get('database')
        source_table = self.job_config['source']['table']
        target_schema = self.job_config['target'].get('schema') or self.job_config['target'].get('database')
        target_table = self.job_config['target']['table']
        batch_size = self.job_config.get('batch_size', 50000)

        try:
            logger.info("Starting Data Transfer Job...")
            logger.info(f"Source: {self.job_config['source']['system']} ({source_schema}.{source_table})")
            logger.info(f"Target: {self.job_config['target']['system']} ({target_schema}.{target_table})")

            # 1. Connect
            self.source_connector.connect()
            self.target_connector.connect()

            # 2. Check Target Table Existence
            if not self.target_connector.table_exists(target_schema, target_table):
                logger.info(f"Target table {target_schema}.{target_table} does not exist. Initiating auto-creation.")

                # 3. Read Source Schema
                source_columns = self.source_connector.read_schema(source_schema, source_table)

                # 4. Generate DDL & Create Table
                pii_columns = self.job_config.get('pii_columns', [])
                ddl = self.schema_manager.generate_create_table_ddl(source_columns, target_schema, target_table, pii_columns)
                logger.debug(f"Generated DDL:\n{ddl}")
                self.target_connector.create_table(target_schema, target_table, ddl)
            else:
                logger.info(f"Target table {target_schema}.{target_table} exists. Proceeding with load.")

            # 5. Extract, Mask, Load
            # Support incremental mode? For now, implementing 'full' based on prompt requirement (and "framework ready").
            # If incremental, we'd need a watermark column. Assuming full load logic for now (append/truncate).
            # If full mode, we might want to truncate target first?
            # Prompt says "mode: full # full or incremental". Usually 'full' implies truncate-load.
            # But the prompt doesn't explicitly ask for truncate. I'll stick to append to be safe or maybe a warning.
            # "framework ready" usually means we construct the loop.

            # Note: For strict full load, usually we truncate target.
            # I will assume append behavior for safety in this utility unless explicitly told to truncate.

            total_batches = 0
            retries = self.job_config.get('retries', 3)
            retry_delay = self.job_config.get('retry_delay', 5)

            for batch_df in self.source_connector.read_data(source_schema, source_table, batch_size=batch_size):
                if batch_df.empty:
                    break

                # Retry loop for processing batch
                for attempt in range(retries + 1):
                    try:
                        # 6. Masking
                        # We work on a copy if we want to be safe, but masking is idempotent usually (replacing with XXXXX)
                        # However, masking modifies inplace. If we retry, we might be masking already masked data.
                        # This is fine for "XXXXX", but if logic was complex, we should copy.
                        # For safety against potential side effects in mask_dataframe, let's copy.
                        current_batch = batch_df.copy()
                        current_batch = self.masker.mask_dataframe(current_batch)

                        # 7. Load
                        self.target_connector.write_data(current_batch, target_schema, target_table)

                        rows_copied += len(current_batch)
                        total_batches += 1
                        logger.info(f"Processed batch {total_batches}: {len(current_batch)} rows.")
                        break # Success, exit retry loop
                    except Exception as e:
                        if attempt < retries:
                            logger.warning(f"Batch processing failed. Retrying ({attempt+1}/{retries}) in {retry_delay}s... Error: {e}")
                            time.sleep(retry_delay)
                        else:
                            logger.error(f"Batch processing failed after {retries} retries. Error: {e}")
                            raise e

            status = "SUCCESS"
            logger.info(f"Transfer completed successfully. Total rows: {rows_copied}")

        except Exception as e:
            logger.error(f"Job failed: {e}", exc_info=True)
            error_message = str(e)
            status = "FAILED"
            raise

        finally:
            duration = time.time() - start_time

            # 8. Audit Logging
            # Log irrespective of success/failure
            try:
                self.audit_logger.log_run(
                    source_info=self.job_config['source'],
                    target_info=self.job_config['target'],
                    status=status,
                    rows_copied=rows_copied,
                    duration=duration,
                    error_message=error_message
                )
            except Exception as audit_err:
                 logger.error(f"Failed to write audit log: {audit_err}")

            # Close connections
            if self.source_connector:
                try:
                    self.source_connector.close()
                except: pass
            if self.target_connector:
                try:
                    self.target_connector.close()
                except: pass
