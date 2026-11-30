"""Step 3 (helper): Export a random set of opinions to read when writing the
benchmark questions.

The spreadsheet shows each case's opening and closing text (the disposition,
such as "ORDERED that the judgment is affirmed", is usually at the end) plus
a link to the full opinion. You write the questions yourself in
data/benchmark/questions.csv; see docs/writing_questions.md.

Usage:
    python src/03_candidate_cases.py --n 90
"""

import argparse
import random

import pandas as pd

from common import ensure_dir, format_sheet, load_config, read_jsonl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--n", type=int, default=80,
                    help="random cases to export for question writing (30 are needed)")
    args = ap.parse_args()
    cfg = load_config(args.config)

    opinions = read_jsonl(cfg["paths"]["raw"] / "opinions.jsonl")
    rng = random.Random(cfg["seed"] + 3)
    picked = rng.sample(opinions, min(args.n, len(opinions)))

    rows = []
    for op in picked:
        words = op["text"].split()
        rows.append({
            "cluster_id": op["cluster_id"],
            "case_name": op["case_name"],
            "date_filed": op["date_filed"],
            "n_words": op["n_words"],
            "url": op["url"],
            "opening": " ".join(words[:120]),
            "ending": " ".join(words[-150:]),
            "use_for_question": "",
        })

    out = ensure_dir(cfg["paths"]["benchmark"]) / "candidate_cases.xlsx"
    with pd.ExcelWriter(out, engine="openpyxl") as xl:
        pd.DataFrame(rows).to_excel(xl, index=False, sheet_name="cases")
        format_sheet(xl.sheets["cases"], (12, 40, 12, 9, 30, 70, 70, 16))
    print(f"Wrote {len(rows)} cases to {out}")


if __name__ == "__main__":
    main()
