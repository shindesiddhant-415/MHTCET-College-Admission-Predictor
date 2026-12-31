"""
Module: parse_seat_matrix.py
Purpose: Stream-parse all official Maharashtra State CET Cell Seat Matrix PDFs (2023-2027)
into dataset/processed/seat_matrix.csv, preserving exact choice codes (e.g. regular vs E off-campus).
"""

import os
import re
import json
import pymupdf
import pandas as pd

from src.data.parse_cutoff_tables import _normalize_inst_code, _normalize_choice_code

INST_RE = re.compile(r'^(\d{4,5})\s+-\s+(.+?)\s*$')
CHOICE_RE = re.compile(r'^(\d{4,5}[A-Z0-9]{4,8})$')
INT_RE = re.compile(r'^\d+$')
EWS_RE = re.compile(r'Economically Weaker Section.*?Seats:\s*(\d+)', re.I)
TFWS_RE = re.compile(r'Tution Fee Waiver Scheme Choice Code:\s*([A-Z0-9]+).*?Seats:\s*(\d+)', re.I | re.S)


def parse_pdf_seat_matrix(pdf_path: str, academic_year: str):
    doc = pymupdf.open(pdf_path)
    pdf_name = os.path.basename(pdf_path)
    rows = []

    for page_idx in range(len(doc)):
        text = doc[page_idx].get_text("text")
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        n = len(lines)

        inst_code = None
        inst_name = None
        inst_status = "Unknown"

        for idx, line in enumerate(lines):
            m_inst = INST_RE.match(line)
            if m_inst and not CHOICE_RE.match(line):
                inst_code = m_inst.group(1).zfill(5)
                inst_name = m_inst.group(2).strip()
                if idx + 1 < n and not lines[idx + 1].startswith("CAP Seats"):
                    inst_status = lines[idx + 1]
                break

        # Extract EWS and TFWS metadata for the page
        ews_match = EWS_RE.search(text)
        ews_seats = int(ews_match.group(1)) if ews_match else 0

        tfws_match = TFWS_RE.search(text)
        tfws_code = tfws_match.group(1).strip() if tfws_match else ""
        tfws_seats = int(tfws_match.group(2)) if tfws_match else 0

        # Find the choice code line (occurs after "Orphan*" table header)
        for i, line in enumerate(lines):
            if CHOICE_RE.match(line):
                choice_code = _normalize_choice_code(line)
                derived_inst = _normalize_inst_code(choice_code, inst_code or "")
                # Gather branch name lines until 5+ consecutive integers appear (SI, MS, Minority, AI, Inst, Orphan...)
                branch_parts = []
                j = i + 1
                while j < n and not INT_RE.match(lines[j]):
                    # Guard against non-course footer text
                    if lines[j] == "Category":
                        break
                    branch_parts.append(lines[j])
                    j += 1

                nums = []
                while j < n and INT_RE.match(lines[j]) and len(nums) < 7:
                    nums.append(int(lines[j]))
                    j += 1

                if branch_parts and len(nums) >= 6:
                    branch_name = " ".join(branch_parts).strip()
                    si = nums[0]
                    ms_seats = nums[1]
                    minority_seats = nums[2]
                    ai_seats = nums[3]
                    inst_seats = nums[4]
                    orphan_seats = nums[5] + (nums[6] if len(nums) >= 7 else 0)

                    rows.append({
                        "academic_year": academic_year,
                        "institute_code": derived_inst or inst_code,
                        "institute_name": inst_name or f"Institute {derived_inst}",
                        "course_code": choice_code,
                        "branch_name": branch_name,
                        "institute_status": inst_status,
                        "total_intake": si,
                        "state_seats": ms_seats,
                        "minority_seats": minority_seats,
                        "all_india_seats": ai_seats,
                        "institute_seats": inst_seats,
                        "orphan_seats": orphan_seats,
                        "ews_seats": ews_seats,
                        "tfws_seats": tfws_seats,
                        "tfws_choice_code": tfws_code,
                        "source_file": pdf_name,
                        "source_page": page_idx + 1,
                    })
                break

    doc.close()
    return rows


def parse_all_seat_matrices(
    config_path="config/sources.json",
    output_csv="dataset/processed/seat_matrix.csv"
):
    with open(config_path, "r") as f:
        config = json.load(f)

    all_rows = []
    for src in config["sources"]:
        if src["document_type"] != "seat_matrix":
            continue
        pdf_path = src["local_path"]
        if not os.path.exists(pdf_path):
            print(f"Warning: Missing {pdf_path}, skipping.")
            continue
        print(f"Parsing seat matrix {src['file_name']} ({src['academic_year']})...", flush=True)
        rows = parse_pdf_seat_matrix(pdf_path, src["academic_year"])
        print(f"  -> Extracted {len(rows):,} course intake rows", flush=True)
        all_rows.extend(rows)

    df = pd.DataFrame(all_rows)
    os.makedirs(os.path.dirname(output_csv), exist_ok=True)
    df.to_csv(output_csv, index=False)
    print(f"\nSaved {len(df):,} total official seat-matrix rows to {output_csv}")
    return df


if __name__ == "__main__":
    parse_all_seat_matrices()
