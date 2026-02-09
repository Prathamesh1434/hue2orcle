import unittest
from unittest.mock import MagicMock, patch
import pandas as pd
import sys
import os

# Assume we run from the parent directory of data_transfer_utility or have it in PYTHONPATH
# OR we run from data_transfer_utility directory and have src as a package.

# The most robust way for this structure:
# Run: python3 -m data_transfer_utility.tests.test_transfer
# From: Parent of data_transfer_utility
# Imports: from data_transfer_utility.src.data_transfer import ...

try:
    from data_transfer_utility.src.data_transfer import DataTransferEngine
    from data_transfer_utility.src.config_loader import ConfigLoader
    from data_transfer_utility.src.masking import DataMasker
    from data_transfer_utility.src.schema_manager import SchemaManager
except ImportError:
    # Fallback if running from inside data_transfer_utility (e.g. standard project root)
    # Then src is a package.
    from src.data_transfer import DataTransferEngine
    from src.config_loader import ConfigLoader
    from src.masking import DataMasker
    from src.schema_manager import SchemaManager

class TestDataTransfer(unittest.TestCase):
    def setUp(self):
        self.job_config = {
            'source': {'system': 'oracle', 'environment': 'PROD', 'table': 'EMP', 'schema': 'HR'},
            'target': {'system': 'hive', 'environment': 'UAT', 'table': 'EMP_COPY', 'schema': 'default'},
            'pii_columns': ['email'],
            'mode': 'full',
            'batch_size': 100
        }
        self.connections_config = {
            'oracle': {'PROD': {'host': 'h', 'port': 1521, 'service': 's', 'user': 'u', 'password': 'p'}},
            'hive': {'UAT': {'host': 'h', 'port': 10000, 'database': 'd', 'user': 'u'}}
        }

    # Patch where the class is looked up, which is in data_transfer module
    # But we imported DataTransferEngine from ...
    # So we should patch 'data_transfer_utility.src.data_transfer.OracleConnector' etc.
    # To be safe, we can patch the imported name if we knew the full path.
    # Or patch where it's used.

    # If we imported from src.data_transfer, we patch src.data_transfer.OracleConnector

    @patch('src.data_transfer.OracleConnector')
    @patch('src.data_transfer.HiveConnector')
    def test_run_transfer_flow(self, MockHive, MockOracle):
        # ... logic same as before ...
        # Setup Mocks
        oracle_instance = MockOracle.return_value
        hive_instance = MockHive.return_value

        # Mock Schema Reading
        oracle_instance.read_schema.return_value = [
            {'name': 'ID', 'type': 'NUMBER', 'scale': 0},
            {'name': 'EMAIL', 'type': 'VARCHAR2'}
        ]

        # Mock Data Reading
        df = pd.DataFrame({'ID': [1, 2], 'EMAIL': ['a@b.com', 'c@d.com']})
        oracle_instance.read_data.return_value = iter([df])

        hive_instance.table_exists.return_value = False

        engine = DataTransferEngine(self.job_config, self.connections_config)
        engine.run()

        oracle_instance.connect.assert_called_once()
        hive_instance.connect.assert_called_once()
        hive_instance.create_table.assert_called_once()

        data_write_calls = [
            args for args in hive_instance.write_data.call_args_list
            if 'EMAIL' in args[0][0].columns
        ]
        self.assertTrue(len(data_write_calls) > 0)

        written_df = data_write_calls[0][0][0]
        self.assertTrue((written_df['EMAIL'] == 'XXXXX').all())

        audit_write_calls = [
            args for args in hive_instance.write_data.call_args_list
            if 'job_id' in args[0][0].columns
        ]
        self.assertEqual(len(audit_write_calls), 1)

    def test_masking(self):
        masker = DataMasker(['ssn', 'phone'])
        df = pd.DataFrame({
            'name': ['Alice', 'Bob'],
            'ssn': ['123', '456'],
            'phone': [999, 888]
        })
        masked_df = masker.mask_dataframe(df)
        self.assertEqual(masked_df['ssn'].iloc[0], 'XXXXX')
        self.assertEqual(masked_df['phone'].iloc[0], 'XXXXX')
        self.assertEqual(masked_df['name'].iloc[0], 'Alice')

    def test_schema_manager(self):
        sm = SchemaManager('oracle', 'hive')
        cols = [{'name': 'SALARY', 'type': 'NUMBER', 'scale': 2}]
        ddl = sm.generate_create_table_ddl(cols, 'db', 'tbl')
        self.assertIn("`SALARY` DOUBLE", ddl)

        ddl_pii = sm.generate_create_table_ddl(cols, 'db', 'tbl', pii_columns=['SALARY'])
        self.assertIn("`SALARY` STRING", ddl_pii)

if __name__ == '__main__':
    unittest.main()
