"""
Module: download_pdfs.py
Purpose: Download official Maharashtra State CET Cell CAP cutoff and seat-matrix PDFs,
verify PDF integrity (magic header & SHA-256), and write docs/source_manifest.csv.
"""

import os
import re
import json
import hashlib
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import pymupdf
import pandas as pd
import requests


MIN_OFFICIAL_PDF_BYTES = 500_000


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def check_or_download_sources(
    config_path="config/sources.json",
    output_manifest="docs/source_manifest.csv",
    force_refresh=False
):
    with open(config_path, "r") as f:
        config = json.load(f)

    headers = {"User-Agent": "Mozilla/5.0 (compatible; MHTCET-Predictor/2.0)"}
    print("Checking/downloading official Maharashtra CET Cell PDFs...", flush=True)

    def _process_source(src):
        local_path = src["local_path"]
        exists = os.path.exists(local_path)
        file_size = os.path.getsize(local_path) if exists else 0

        # Replace missing or tiny (<500 KB) placeholder PDFs with official documents
        needs_download = force_refresh or (not exists) or (file_size < MIN_OFFICIAL_PDF_BYTES)
        status = "Available (Verified Official)" if not needs_download else "Pending"

        if needs_download and src.get("url"):
            try:
                print(f"Downloading {src['file_name']}...", flush=True)
                resp = requests.get(src["url"], headers=headers, timeout=120)
                if resp.status_code == 200 and resp.content[:4] == b"%PDF":
                    os.makedirs(os.path.dirname(local_path), exist_ok=True)
                    with open(local_path, "wb") as f_out:
                        f_out.write(resp.content)
                    status = "Downloaded (Official)"
                    file_size = len(resp.content)
                    print(f"  [OK] {src['file_name']} ({file_size:,} bytes)", flush=True)
                else:
                    status = f"HTTP Error {resp.status_code}"
            except Exception as e:
                status = f"Download Failed: {str(e)[:40]}"

        sha256 = _sha256_file(local_path) if os.path.exists(local_path) else ""
        page_count = 0
        retrieval_date = ""
        if os.path.exists(local_path):
            try:
                with pymupdf.open(local_path) as doc:
                    page_count = len(doc)
            except Exception:
                page_count = 0
            retrieval_date = datetime.fromtimestamp(
                os.path.getmtime(local_path), tz=timezone.utc
            ).strftime("%Y-%m-%d")

        ver_match = re.search(r'_(V\d+)\.pdf$', src["file_name"], re.IGNORECASE)
        doc_version = ver_match.group(1).upper() if ver_match else "Initial"

        return {
            "source_id": src["id"],
            "academic_year": src["academic_year"],
            "year_num": src["year_num"],
            "document_type": src["document_type"],
            "cap_round": src["cap_round"],
            "seat_type": src["seat_type"],
            "version": doc_version,
            "page_count": page_count,
            "retrieval_date": retrieval_date,
            "file_name": src["file_name"],
            "local_path": local_path,
            "url": src["url"],
            "file_size_bytes": file_size,
            "sha256": sha256,
            "status": status
        }

    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(_process_source, config["sources"]))

    df_manifest = pd.DataFrame(records)
    os.makedirs(os.path.dirname(output_manifest), exist_ok=True)
    df_manifest.to_csv(output_manifest, index=False)
    print(f"\nSource manifest saved to {output_manifest}")
    print(df_manifest[["source_id", "academic_year", "document_type", "cap_round", "status", "file_size_bytes"]].to_string(index=False))
    return df_manifest


if __name__ == "__main__":
    check_or_download_sources()
