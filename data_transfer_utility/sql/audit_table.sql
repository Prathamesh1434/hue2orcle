-- Oracle Syntax
CREATE TABLE transfer_audit_log (
    job_id VARCHAR2(36) PRIMARY KEY,
    run_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    source_system VARCHAR2(50),
    source_env VARCHAR2(50),
    source_table VARCHAR2(100),
    target_system VARCHAR2(50),
    target_env VARCHAR2(50),
    target_table VARCHAR2(100),
    rows_copied NUMBER,
    status VARCHAR2(20),
    duration_seconds NUMBER(10, 2)
);

-- Hive Syntax
-- CREATE TABLE transfer_audit_log (
--     job_id STRING,
--     run_timestamp TIMESTAMP,
--     source_system STRING,
--     source_env STRING,
--     source_table STRING,
--     target_system STRING,
--     target_env STRING,
--     target_table STRING,
--     rows_copied BIGINT,
--     status STRING,
--     duration_seconds DOUBLE
-- ) STORED AS PARQUET;
