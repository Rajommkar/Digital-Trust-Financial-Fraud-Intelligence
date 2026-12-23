"""Execute Phase 3 SQL analytical queries and save formatted results to docs/."""

from __future__ import annotations

import logging
from pathlib import Path
import re
import pandas as pd

from src.ingestion.db_utils import get_sqlalchemy_engine

logger = logging.getLogger(__name__)

SQL_PATH = Path("sql/analytical_queries.sql")
OUTPUT_MD = Path("docs/sql_analytics_results.md")


def parse_named_queries(sql_text: str) -> list[tuple[str, str]]:
    """Split SQL file into (title, sql_statement) pairs using Q1..Q8 headers."""
    blocks = re.split(r"(?=-- Q\d+:)", sql_text)
    queries: list[tuple[str, str]] = []
    for block in blocks:
        stripped = block.strip()
        if not stripped or not stripped.startswith("-- Q"):
            continue
        lines = stripped.splitlines()
        title = lines[0].lstrip("- ").strip()
        # Remove leading comment lines to keep clean SQL
        sql_lines = [ln for ln in lines if not ln.strip().startswith("--")]
        stmt = "\n".join(sql_lines).strip().rstrip(";")
        if stmt:
            queries.append((title, stmt))
    return queries


def df_to_markdown(df: pd.DataFrame) -> str:
    """Format a DataFrame as a GitHub-flavored Markdown table without extra dependencies."""
    if df.empty:
        return "_No rows returned._"
    cols = [str(c) for c in df.columns]
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join(["---"] * len(cols)) + " |"
    rows = [
        "| " + " | ".join(str(v) for v in row) + " |"
        for row in df.itertuples(index=False, name=None)
    ]
    return "\n".join([header, sep, *rows])


def run_all_queries(sql_path: Path = SQL_PATH, output_md: Path = OUTPUT_MD) -> None:
    """Run each analytical SQL query against PostgreSQL and write Markdown report."""
    sql_text = sql_path.read_text(encoding="utf-8")
    queries = parse_named_queries(sql_text)
    engine = get_sqlalchemy_engine()

    md_lines = [
        "# Phase 3: Advanced SQL Analytical Results",
        "",
        "Executed directly against PostgreSQL `fraud_intelligence`.",
        "",
    ]

    with engine.connect() as conn:
        for title, stmt in queries:
            logger.info("Running %s...", title)
            df = pd.read_sql_query(stmt, conn)
            md_lines.append(f"## {title}")
            md_lines.append("")
            md_lines.append(df_to_markdown(df))
            md_lines.append("")
            print(f"\n=== {title} ===")
            print(df.to_string(index=False))

    output_md.parent.mkdir(parents=True, exist_ok=True)
    output_md.write_text("\n".join(md_lines), encoding="utf-8")
    logger.info("Saved SQL analytical report to %s", output_md)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    run_all_queries()
