"""Load cleaned Parquet tables into PostgreSQL using fast psycopg COPY."""

from __future__ import annotations

import io
import logging
from pathlib import Path
import pandas as pd

from src.ingestion.db_utils import execute_sql_file, get_psycopg_connection
from src.preprocessing.clean_data import PROCESSED_DIR, run_cleaning_pipeline

logger = logging.getLogger(__name__)


def copy_dataframe_to_table(conn, df: pd.DataFrame, table_name: str) -> None:
    """Bulk-load a DataFrame into PostgreSQL via COPY FROM STDIN."""
    cols = list(df.columns)
    col_list = ", ".join(cols)
    buffer = io.StringIO()
    # Use \N for NULLs so PostgreSQL COPY handles missing numeric/string values cleanly
    df.to_csv(buffer, index=False, header=False, na_rep="\\N")
    buffer.seek(0)

    copy_sql = f"COPY {table_name} ({col_list}) FROM STDIN WITH (FORMAT CSV, NULL '\\N')"
    with conn.cursor() as cur:
        with cur.copy(copy_sql) as copy:
            while data := buffer.read(65536):
                copy.write(data)
    logger.info("Loaded %d rows into %s", len(df), table_name)


def load_all(recreate_schema: bool = True, processed_dir: Path = PROCESSED_DIR) -> None:
    """Ensure cleaned Parquet files exist, optionally recreate schema, and load into PostgreSQL."""
    proxy_path = processed_dir / "proxy_accounts.parquet"
    tx_path = processed_dir / "transactions_clean.parquet"
    id_path = processed_dir / "identity_clean.parquet"

    if not (proxy_path.exists() and tx_path.exists() and id_path.exists()):
        proxy_df, tx_df, id_df = run_cleaning_pipeline(processed_dir=processed_dir)
    else:
        logger.info("Reading cleaned Parquet files from %s...", processed_dir)
        proxy_df = pd.read_parquet(proxy_path)
        tx_df = pd.read_parquet(tx_path)
        id_df = pd.read_parquet(id_path)

    if recreate_schema:
        logger.info("Applying sql/schema.sql...")
        execute_sql_file("sql/schema.sql")

    with get_psycopg_connection() as conn:
        copy_dataframe_to_table(conn, proxy_df, "proxy_accounts")
        copy_dataframe_to_table(conn, tx_df, "transactions")
        copy_dataframe_to_table(conn, id_df, "transaction_identity")
        conn.commit()

    logger.info("All tables loaded and committed to PostgreSQL.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    load_all(recreate_schema=True)
