"""
Module: build_database.py
Purpose: Build an indexed SQLite database (dataset/processed/mhtcet.db) and compressed CSV backup
from parsed official CET datasets for fast, low-memory querying in production.
"""

import os
import sqlite3
import pandas as pd


def build_sqlite_db(
    cutoffs_csv="dataset/processed/cutoffs_long.csv",
    seat_matrix_csv="dataset/processed/seat_matrix.csv",
    manifest_csv="docs/source_manifest.csv",
    quality_csv="dataset/processed/data_quality_report.csv",
    db_path="dataset/processed/mhtcet.db",
    gz_csv="dataset/processed/cutoffs_long.csv.gz",
):
    print("Loading parsed CSVs to build indexed SQLite database...", flush=True)
    df_cut = pd.read_csv(cutoffs_csv, dtype={"institute_code": str, "course_code": str})
    df_sm = pd.read_csv(seat_matrix_csv, dtype={"institute_code": str, "course_code": str})
    df_man = pd.read_csv(manifest_csv)
    df_qual = pd.read_csv(quality_csv)

    # Save compressed CSV backup for repository portability (<10 MB)
    print(f"Writing compressed archive {gz_csv}...", flush=True)
    df_cut.to_csv(gz_csv, index=False, compression="gzip")

    if os.path.exists(db_path):
        os.remove(db_path)

    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        df_cut.to_sql("cutoffs", conn, if_exists="replace", index=False)
        df_sm.to_sql("seat_matrix", conn, if_exists="replace", index=False)
        df_man.to_sql("source_manifest", conn, if_exists="replace", index=False)
        df_qual.to_sql("data_quality", conn, if_exists="replace", index=False)

        cur = conn.cursor()
        cur.execute("CREATE INDEX idx_cut_yr_rd_cat ON cutoffs(academic_year, cap_round, seat_category_code)")
        cur.execute("CREATE INDEX idx_cut_inst_branch ON cutoffs(institute_name, branch_name)")
        cur.execute("CREATE INDEX idx_cut_course ON cutoffs(course_code)")
        cur.execute("CREATE INDEX idx_sm_yr_inst_branch ON seat_matrix(academic_year, institute_name, branch_name)")
        cur.execute("CREATE INDEX idx_sm_course ON seat_matrix(course_code)")
        conn.commit()
    finally:
        conn.close()

    db_mb = os.path.getsize(db_path) / (1024 * 1024)
    gz_mb = os.path.getsize(gz_csv) / (1024 * 1024)
    print(f"[OK] Built SQLite DB: {db_path} ({db_mb:.2f} MB) | Compressed CSV: {gz_csv} ({gz_mb:.2f} MB)")


if __name__ == "__main__":
    build_sqlite_db()
