import pandas as pd
import logging
from typing import List

logger = logging.getLogger("DataTransferUtility.Masking")

class DataMasker:
    def __init__(self, pii_columns: List[str] = None):
        self.pii_columns = [col.lower() for col in pii_columns] if pii_columns else []

    def mask_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Masks columns in the DataFrame by replacing values with 'XXXXX'.
        """
        if not self.pii_columns:
            return df

        # Identify columns to mask that exist in DataFrame
        # Case-insensitive match
        df_columns_lower = {col.lower(): col for col in df.columns}

        masked_count = 0
        for pii_col in self.pii_columns:
            if pii_col in df_columns_lower:
                original_col_name = df_columns_lower[pii_col]
                df[original_col_name] = "XXXXX"
                masked_count += 1

        if masked_count > 0:
            logger.debug(f"Masked {masked_count} columns in batch.")

        return df
