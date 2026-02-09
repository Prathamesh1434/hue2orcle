# Data Transfer Utility (Oracle ↔ Hive)

A robust, production-ready utility for transferring data between Oracle and Hive environments (PROD ↔ UAT). Supports schema mapping, auto-table creation, PII masking, and comprehensive audit logging.

## 1. Overview
This utility simplifies data movement across environments and systems. It is designed to be:
- **Modular**: Separate components for connection, schema, transfer logic.
- **Configurable**: Driven by YAML configuration files.
- **Auditable**: Logs every transfer attempt to a database table.
- **Secure**: Supports PII masking during transfer.

## 2. Architecture
The utility follows a modular architecture:
- **Connectors**: `OracleConnector` and `HiveConnector` handle database interactions.
- **Schema Manager**: Maps data types between Oracle and Hive and generates DDL.
- **Data Transfer Engine**: Orchestrates the extraction, masking, and loading process using batches.
- **Audit Logger**: Records job execution details.

## 3. Installation

### Prerequisites
- Python 3.10+
- Oracle Client libraries (for `cx_Oracle`)
- Hive client dependencies (e.g., SASL)

### Setup
1. Clone the repository:
   ```bash
   git clone <repo_url>
   cd data_transfer_utility
   ```

2. Run the wrapper script (automatically sets up virtual environment):
   ```bash
   sh scripts/run_transfer.sh --help
   ```

## 4. Configuration

### Connection Configuration (`config/connections.yaml`)
Define database connection details for each environment.
```yaml
oracle:
  PROD:
    host: prod-db
    port: 1521
    service: ORCL
    user: admin
    password: secret_password
  UAT:
    ...

hive:
  PROD:
    host: hive-prod
    port: 10000
    database: default
    user: hive
    auth: NOSASL
  UAT:
    ...
```

### Job Configuration (`config/job_config.yaml`)
Define the source and target for a specific transfer job.
```yaml
source:
  system: oracle
  environment: PROD
  schema: HR
  table: EMPLOYEES

target:
  system: hive
  environment: UAT
  schema: hr_uat
  table: employees_copy

pii_columns:
  - email
  - ssn

mode: full
batch_size: 50000
```

## 5. Running a Job

### Using the Shell Wrapper (Recommended)
```bash
sh scripts/run_transfer.sh --job-config config/my_job.yaml
```

### Using Python Directly
```bash
source venv/bin/activate
python src/main.py --job-config config/my_job.yaml --connections-config config/connections.yaml
```

## 6. Example Scenarios

### Oracle PROD → Hive UAT
1. Create a job config `oracle_prod_to_hive_uat.yaml`.
2. Set source system to `oracle`, environment `PROD`.
3. Set target system to `hive`, environment `UAT`.
4. Run the utility.

### Hive UAT → Oracle UAT
1. Create a job config `hive_uat_to_oracle_uat.yaml`.
2. Set source system to `hive`.
3. Set target system to `oracle`.
4. Run the utility.

## 7. PII Masking
To mask sensitive data, list the column names in the `pii_columns` section of the job config.
- The utility replaces values in these columns with `"XXXXX"`.
- This happens in-memory before writing to the target.
- Target column type will be forced to `STRING` (Hive) or `VARCHAR2` (Oracle) to accommodate the masked value.

## 8. Audit Logging
Every run is logged to the `transfer_audit_log` table.
The table is expected to exist in the target database (default behavior). You can create it using the SQL script provided:
`sql/audit_table.sql`

Columns logged:
- `job_id`: Unique run identifier.
- `rows_copied`: Number of records transferred.
- `status`: SUCCESS or FAILED.
- `duration_seconds`: Execution time.
- `error_message`: Details if failed.

## 9. Troubleshooting
- **Connection Errors**: Check `config/connections.yaml` and network connectivity. Ensure Oracle Client is installed.
- **Table Creation Errors**: Check permissions in the target database.
- **Type Mismatch**: Verify source data types. `SchemaManager` handles standard mappings, but complex types might need manual intervention.
- **Logs**: Check `logs/data_transfer.log` for detailed execution logs.

## 10. Future Enhancements
- Incremental load support (using watermark columns).
- Parallel processing for faster transfer.
- Integration with external Vault for password management.
- Email notifications on failure.
