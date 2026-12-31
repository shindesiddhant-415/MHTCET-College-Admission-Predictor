"""
Module: parse_cutoff_tables.py
Purpose: Stream-parse all official Maharashtra State CET Cell CAP cutoff PDFs
into a clean, verified long-format CSV (dataset/processed/cutoffs_long.csv)
covering all Maharashtra engineering colleges, choice codes, pools, categories, and stages.
"""

import os
import re
import json
import pymupdf
import pandas as pd

POOL_NAMES = {
    "State Level",
    "State Level Seats",
    "Home University Seats Allotted to Home University Candidates",
    "Home University Seats Allotted to Other Than Home University Candidates",
    "Other Than Home University Seats Allotted to Home University Candidates",
    "Other Than Home University Seats Allotted to Other Than Home University Candidates",
    "Minority Seats",
}

STAGE_TOKENS = {"I", "II", "III", "IV", "V", "VI", "I-Non PWD", "II-Non PWD"}

# Valid category suffixes (S=State Level, H=Home Univ, O=Other Than Home Univ, MI=Minority, TFWS, EWS, ORPHAN*)
VALID_CAT_RE = re.compile(
    r'^(?:[GL](?:OPEN|SC|ST|VJ|NT1|NT2|NT3|OBC|SEBC)[SHO]|'
    r'PWD(?:OPEN|SC|ST|VJ|NT1|NT2|NT3|OBC|SEBC)[SHO]|'
    r'PWDR(?:OPEN|SC|ST|VJ|NT1|NT2|NT3|OBC|SEBC)[SHO]|'
    r'DEF(?:OPEN|SC|ST|VJ|NT1|NT2|NT3|OBC|SEBC)[SHO]|'
    r'DEFR(?:OPEN|SC|ST|VJ|NT1|NT2|NT3|OBC|SEBC)[SHO]|'
    r'TFWS|EWS|MI|MI-MH|MI-AI|ORPHAN[IN]?|PWDROBCS|DEFROBCS)$'
)

INST_HEADER_RE = re.compile(r'^(\d{4,5})\s+-\s+(.+?)\s*$')
CHOICE_HEADER_RE = re.compile(r'^(\d{4,5}[A-Z0-9]{4,8})\s+-\s+(.+?)\s*$')
MERIT_RE = re.compile(r'^(\d+)$')
PCT_RE = re.compile(r'^\((\d+(?:\.\d+)?)\)$')
INLINE_PAIR_RE = re.compile(r'^(\d+)\s+\((\d+(?:\.\d+)?)\)$')


def _normalize_choice_code(choice_code: str) -> str:
    """Ensure leading zero on 2023 4-digit-institute choice codes (e.g. 100219110 -> 0100219110, 100219111T -> 0100219111T)."""
    m = re.match(r'^(\d+)([A-Z]*)$', choice_code.strip())
    if m and len(m.group(1)) == 9:
        return "0" + m.group(1) + m.group(2)
    return choice_code.strip()


def _normalize_inst_code(choice_code: str, fallback_inst: str = "") -> str:
    """Extract canonical 5-digit institute code from a normalized choice code."""
    norm_code = _normalize_choice_code(choice_code)
    m = re.match(r'^(\d+)', norm_code)
    if m and len(m.group(1)) >= 10:
        return m.group(1)[:5]
    return fallback_inst.zfill(5) if fallback_inst else ""


def _infer_region(inst_name: str) -> str:
    """Infer city/region from official institute name."""
    lower = inst_name.lower()
    city_map = [
        ("pune", "Pune"), ("alandi", "Pune"), ("pimpri", "Pune"), ("chinchwad", "Pune"),
        ("akurdi", "Pune"), ("nigdi", "Pune"), ("baramati", "Pune"), ("talegaon", "Pune"),
        ("lonavala", "Pune"), ("saswad", "Pune"), ("narayangaon", "Pune"),
        ("mumbai", "Mumbai"), ("matunga", "Mumbai"), ("andheri", "Mumbai"), ("bandra", "Mumbai"),
        ("vile parle", "Mumbai"), ("chembur", "Mumbai"), ("wadala", "Mumbai"), ("borivali", "Mumbai"),
        ("kurla", "Mumbai"), ("sion", "Mumbai"), ("dadar", "Mumbai"), ("powai", "Mumbai"),
        ("navi mumbai", "Navi Mumbai"), ("kharghar", "Navi Mumbai"), ("nerul", "Navi Mumbai"),
        ("panvel", "Navi Mumbai"), ("airoli", "Navi Mumbai"), ("vashi", "Navi Mumbai"),
        ("thane", "Thane"), ("kalyan", "Thane"), ("dombivli", "Thane"), ("ulhasnagar", "Thane"),
        ("ambernath", "Thane"), ("karjat", "Raigad"), ("raigad", "Raigad"),
        ("nagpur", "Nagpur"), ("hingna", "Nagpur"), ("ramtek", "Nagpur"), ("wardha", "Wardha"),
        ("nashik", "Nashik"), ("chandwad", "Nashik"), ("yeola", "Nashik"),
        ("sambhajinagar", "Chhatrapati Sambhajinagar"), ("aurangabad", "Chhatrapati Sambhajinagar"),
        ("amravati", "Amravati"), ("shegaon", "Buldhana"), ("akola", "Akola"), ("yavatmal", "Yavatmal"),
        ("sangli", "Sangli"), ("miraj", "Sangli"), ("islampur", "Sangli"),
        ("kolhapur", "Kolhapur"), ("ichalkaranji", "Kolhapur"), ("warana", "Kolhapur"),
        ("karad", "Satara"), ("satara", "Satara"),
        ("solapur", "Solapur"), ("pandharpur", "Solapur"), ("barshi", "Solapur"),
        ("nanded", "Nanded"), ("latur", "Latur"), ("parbhani", "Parbhani"),
        ("jalgaon", "Jalgaon"), ("dhule", "Dhule"), ("ahmednagar", "Ahilyanagar"),
        ("ahilyanagar", "Ahilyanagar"), ("kopargaon", "Ahilyanagar"), ("loni", "Ahilyanagar"),
        ("sangamner", "Ahilyanagar"), ("chandrapur", "Chandrapur"), ("ratnagiri", "Ratnagiri"),
        ("sindhudurg", "Sindhudurg"), ("palghar", "Palghar"), ("vasai", "Palghar"), ("boisar", "Palghar"),
    ]
    for kw, region in city_map:
        if kw in lower:
            return region
    if "coep technological university" in lower:
        return "Pune"
    return "Maharashtra"


def parse_pdf_cutoffs(pdf_path: str, academic_year: str, year_num: int, cap_round: int, seat_type: str):
    """Stream-parse a single official CET cutoff PDF and return a list of dicts."""
    doc = pymupdf.open(pdf_path)
    pdf_name = os.path.basename(pdf_path)
    rows = []

    curr_inst_code = None
    curr_inst_name = None
    curr_choice_code = None
    curr_branch_name = None
    curr_status = "Unknown"
    curr_home_univ = "Unknown"
    curr_pool = None
    pending_cats = []

    for page_idx in range(len(doc)):
        text = doc[page_idx].get_text("text")
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        n = len(lines)
        i = 0

        while i < n:
            line = lines[i]

            # Skip common header/footer noise lines
            if (
                line in {"D", "i", "r", "Stage"}
                or line.startswith("State Common Entrance Test Cell")
                or line.startswith("Cut Off List")
                or line.startswith("Degree Courses In Engineering")
                or line.startswith("Government of Maharashtra")
                or line.startswith("Legends:")
                or line.startswith("Maharashtra State Seats")
                or line.startswith("Figures in bracket")
            ):
                i += 1
                continue

            # 1. Choice code + Branch header (must check before INST_HEADER_RE because digits overlap)
            m_choice = CHOICE_HEADER_RE.match(line)
            if m_choice:
                curr_choice_code = _normalize_choice_code(m_choice.group(1))
                curr_branch_name = m_choice.group(2).strip()
                derived_inst = _normalize_inst_code(curr_choice_code, curr_inst_code or "")
                if derived_inst:
                    curr_inst_code = derived_inst
                curr_pool = None
                pending_cats = []
                i += 1
                continue

            # 2. Institute header
            m_inst = INST_HEADER_RE.match(line)
            if m_inst:
                curr_inst_code = m_inst.group(1).zfill(5)
                curr_inst_name = m_inst.group(2).strip()
                curr_pool = None
                pending_cats = []
                i += 1
                continue

            # 3. Status block
            if line == "Status:":
                if i + 1 < n:
                    status_line = lines[i + 1]
                    if "Home University :" in status_line:
                        parts = status_line.split("Home University :", 1)
                        curr_status = parts[0].strip()
                        curr_home_univ = parts[1].strip()
                    else:
                        curr_status = status_line.strip()
                        curr_home_univ = "Unknown"
                    i += 2
                else:
                    i += 1
                continue

            # 4. Pool header
            if line in POOL_NAMES:
                curr_pool = line
                pending_cats = []
                i += 1
                continue

            # 5. Stage token followed by (merit_no, percentile) data pairs
            if line in STAGE_TOKENS and curr_pool and pending_cats:
                stage_val = line
                j = i + 1
                pairs = []
                while j < n:
                    tok = lines[j]
                    m_inline = INLINE_PAIR_RE.match(tok)
                    if m_inline:
                        pairs.append((int(m_inline.group(1)), float(m_inline.group(2))))
                        j += 1
                        continue
                    m_merit = MERIT_RE.match(tok)
                    if m_merit and (j + 1 < n):
                        m_pct = PCT_RE.match(lines[j + 1])
                        if m_pct:
                            pairs.append((int(m_merit.group(1)), float(m_pct.group(1))))
                            j += 2
                            continue
                    break

                if pairs and curr_inst_code and curr_choice_code:
                    # Handle case where page split puts leftover categories in pending_cats
                    pair_count = min(len(pending_cats), len(pairs))
                    inst_name_clean = curr_inst_name or f"Institute {curr_inst_code}"
                    region = _infer_region(inst_name_clean)
                    is_womens = (
                        "women" in inst_name_clean.lower()
                        or "mahila" in inst_name_clean.lower()
                        or "girls" in inst_name_clean.lower()
                    )
                    for k in range(pair_count):
                        merit_no, pct_val = pairs[k]
                        if merit_no > 0 and 0.0 <= pct_val <= 100.0:
                            rows.append({
                                "academic_year": academic_year,
                                "year_num": year_num,
                                "cap_round": cap_round,
                                "seat_type": seat_type,
                                "institute_code": curr_inst_code,
                                "institute_name": inst_name_clean,
                                "region": region,
                                "is_womens_college": is_womens,
                                "institute_status": curr_status,
                                "home_university": curr_home_univ,
                                "course_code": curr_choice_code,
                                "branch_name": curr_branch_name,
                                "seat_pool": curr_pool,
                                "seat_category_code": pending_cats[k],
                                "stage_code": stage_val,
                                "merit_no": merit_no,
                                "cutoff_percentile": pct_val,
                                "source_file": pdf_name,
                                "source_page": page_idx + 1,
                            })
                    i = j
                    continue

            # 6. Category column headers inside a pool block
            if curr_pool and re.fullmatch(r'[A-Z0-9\-]{1,12}', line) and not MERIT_RE.match(line):
                # Merge wrapped category fragments like PWDROBC + S -> PWDROBCS
                if (
                    pending_cats
                    and not VALID_CAT_RE.match(pending_cats[-1])
                    and VALID_CAT_RE.match(pending_cats[-1] + line)
                ):
                    pending_cats[-1] = pending_cats[-1] + line
                    i += 1
                    continue
                if VALID_CAT_RE.match(line) or (len(line) >= 3 and line.isupper()):
                    pending_cats.append(line)
                    i += 1
                    continue

            i += 1

    doc.close()
    return rows


def parse_all_cutoff_tables(
    config_path="config/sources.json",
    output_csv="dataset/processed/cutoffs_long.csv"
):
    with open(config_path, "r") as f:
        config = json.load(f)

    all_rows = []
    for src in config["sources"]:
        if src["document_type"] != "cutoff":
            continue
        pdf_path = src["local_path"]
        if not os.path.exists(pdf_path):
            print(f"Warning: Missing {pdf_path}, skipping.")
            continue
        print(f"Parsing {src['file_name']} ({src['academic_year']} Round {src['cap_round']})...", flush=True)
        rows = parse_pdf_cutoffs(
            pdf_path=pdf_path,
            academic_year=src["academic_year"],
            year_num=int(src["year_num"]),
            cap_round=int(src["cap_round"]),
            seat_type=src["seat_type"],
        )
        print(f"  -> Extracted {len(rows):,} records", flush=True)
        all_rows.extend(rows)

    df = pd.DataFrame(all_rows)
    # Deduplicate exact (year, round, choice_code, pool, category, stage) keeping last/most inclusive closing cutoff
    key_cols = ["academic_year", "cap_round", "course_code", "seat_pool", "seat_category_code", "stage_code"]
    df = df.drop_duplicates(subset=key_cols, keep="last").reset_index(drop=True)
    os.makedirs(os.path.dirname(output_csv), exist_ok=True)
    df.to_csv(output_csv, index=False)
    size_mb = os.path.getsize(output_csv) / (1024 * 1024)
    print(f"\nSaved {len(df):,} total official cutoff rows to {output_csv} ({size_mb:.2f} MB)")
    print(f"Distinct institutes: {df['institute_code'].nunique()} | Distinct choice codes: {df['course_code'].nunique()}")
    return df


if __name__ == "__main__":
    parse_all_cutoff_tables()
