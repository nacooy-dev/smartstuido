import os
import logging
import pandas as pd
import mysql.connector
from dotenv import load_dotenv

# --- Configuration ---
load_dotenv()
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Example for one source DB (e.g., a read-only replica of the student affairs system)
SOURCE_DB_CONFIG = {
    "host": os.getenv("SOURCE_XUEGONG_DB_HOST"),
    "user": os.getenv("SOURCE_XUEGONG_DB_USER"),
    "password": os.getenv("SOURCE_XUEGONG_DB_PASSWORD"),
    "database": os.getenv("SOURCE_XUEGONG_DB_NAME"),
}

# Target DB (our central DB) connection details
TARGET_DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "database": os.getenv("DB_NAME"),
}

def extract_from_source(query: str, source_config: dict) -> pd.DataFrame:
    """Extracts data from a source database into a pandas DataFrame."""
    logging.info(f"Extracting data from {source_config.get('host')}/{source_config.get('database')}...")
    try:
        with mysql.connector.connect(**source_config) as conn:
            df = pd.read_sql(query, conn)
            logging.info(f"Successfully extracted {len(df)} rows.")
            return df
    except mysql.connector.Error as e:
        logging.error(f"Failed to extract data: {e}")
        return pd.DataFrame()

def transform_data(df: pd.DataFrame) -> pd.DataFrame:
    """Transforms the extracted data to match the target schema."""
    if df.empty:
        return df
    logging.info("Transforming data...")
    # Example transformation: rename columns, handle missing values, etc.
    # df.rename(columns={'student_no': 'student_id', 'full_name': 'real_name'}, inplace=True)
    # df['enrollment_year'] = pd.to_datetime(df['enrollment_date']).dt.year
    # ... more transformations
    logging.info("Data transformation complete.")
    return df

def load_to_target(df: pd.DataFrame, table_name: str, target_config: dict):
    """Loads the transformed data into the target database."""
    if df.empty:
        logging.warning(f"No data to load for table '{table_name}'.")
        return
    logging.info(f"Loading {len(df)} rows into table '{table_name}'...")
    try:
        with mysql.connector.connect(**target_config) as conn:
            # For production, consider using a more efficient bulk-loading library
            # or SQLAlchemy Core for better performance and safety.
            # This is a simplified example for demonstration.
            # You would construct your INSERT ... ON DUPLICATE KEY UPDATE statement here.
            pass
        logging.info("Data loaded successfully.")
    except mysql.connector.Error as e:
        logging.error(f"Failed to load data into '{table_name}': {e}")

def main():
    """Main ETL process."""
    logging.info("--- Starting ETL Sync Process ---")
    
    # --- Example: Sync Student Profile Data ---
    student_query = "SELECT student_no, full_name, major FROM jiaowu_students_view;" # Example query
    student_df = extract_from_source(student_query, SOURCE_DB_CONFIG)
    transformed_student_df = transform_data(student_df)
    load_to_target(transformed_student_df, "student_profiles", TARGET_DB_CONFIG)
    
    logging.info("--- ETL Sync Process Finished ---")

if __name__ == "__main__":
    main()