import argparse
import logging
import sys
import os

# Ensure the parent directory (project root) is in the python path
# This allows importing 'src' as a package
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.append(parent_dir)

try:
    from src.config_loader import ConfigLoader
    from src.data_transfer import DataTransferEngine
    from src.logger import setup_logger
except ImportError as e:
    # If running as a module (python -m src.main), relative imports might work or package structure is different
    # But for script execution, the above should work.
    # If it fails, try relative import if run as module
    try:
        from .config_loader import ConfigLoader
        from .data_transfer import DataTransferEngine
        from .logger import setup_logger
    except ImportError:
        raise e

def main():
    parser = argparse.ArgumentParser(description="Data Transfer Utility (Hive <-> Oracle)")
    parser.add_argument("--job-config", required=True, help="Path to the job configuration YAML file.")
    parser.add_argument("--connections-config", default="config/connections.yaml", help="Path to connections config file.")

    args = parser.parse_args()

    # Setup logging
    logger = setup_logger()

    logger.info("Initializing Data Transfer Utility...")

    try:
        # Load configs
        # Adjust paths to be relative to CWD if not absolute
        job_config_path = args.job_config
        connections_config_path = args.connections_config

        if not os.path.isabs(job_config_path):
            job_config_path = os.path.abspath(job_config_path)
        if not os.path.isabs(connections_config_path):
            connections_config_path = os.path.abspath(connections_config_path)

        logger.info(f"Loading job config from: {job_config_path}")
        logger.info(f"Loading connections from: {connections_config_path}")

        config_loader = ConfigLoader(connections_config_path)
        connections = config_loader.load_connections()
        job_config = config_loader.load_job_config(job_config_path)

        # Initialize Engine
        engine = DataTransferEngine(job_config, connections)

        # Run
        engine.run()

    except Exception as e:
        logger.critical(f"Critical failure: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    main()
