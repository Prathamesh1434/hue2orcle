import yaml
import os
import logging
from typing import Dict, Any

logger = logging.getLogger("DataTransferUtility")

class ConfigLoader:
    def __init__(self, connections_path: str = "config/connections.yaml"):
        self.connections_path = connections_path

    def load_connections(self) -> Dict[str, Any]:
        """Loads the connection details from the connections.yaml file."""
        return self._load_yaml(self.connections_path)

    def load_job_config(self, job_config_path: str) -> Dict[str, Any]:
        """Loads and validates the job configuration."""
        config = self._load_yaml(job_config_path)
        self.validate_job_config(config)
        return config

    def _load_yaml(self, path: str) -> Dict[str, Any]:
        """Helper to load a YAML file."""
        if not os.path.exists(path):
             error_msg = f"Config file not found: {path}"
             logger.error(error_msg)
             raise FileNotFoundError(error_msg)
        try:
            with open(path, 'r') as f:
                return yaml.safe_load(f)
        except yaml.YAMLError as e:
            logger.error(f"Error parsing YAML file {path}: {e}")
            raise

    def validate_job_config(self, config: Dict[str, Any]):
        """Validates the structure of the job configuration."""
        required_keys = ['source', 'target', 'mode']
        for key in required_keys:
            if key not in config:
                raise ValueError(f"Missing required key in job config: {key}")

        # Validate source and target blocks
        for side in ['source', 'target']:
            sub_config = config.get(side, {})
            sub_required = ['system', 'environment', 'table']

            for k in sub_required:
                if k not in sub_config:
                    raise ValueError(f"Missing required key in '{side}' config: {k}")

            system = sub_config.get('system').lower()
            if system not in ['oracle', 'hive']:
                raise ValueError(f"Invalid system in '{side}': {system}. Must be 'oracle' or 'hive'.")

        # Validate mode
        mode = config.get('mode')
        if mode not in ['full', 'incremental']:
             raise ValueError(f"Invalid mode: {mode}. Must be 'full' or 'incremental'.")

        logger.info("Job configuration validated successfully.")
