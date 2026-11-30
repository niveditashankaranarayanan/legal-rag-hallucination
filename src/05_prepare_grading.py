"""Step 5: Build the grading spreadsheets.

Answers from both conditions are shuffled together and given neutral item
IDs, so you grade without a condition label. (Blinding is partial: RAG
answers cite [S1]-style labels. The README lists this as a limitation.)

Writes to grading/:
  sheet_main.xlsx            every answer; you grade all of them
  sheet_second_grader.xlsx   a random subset for an independent second grader
  sheet_regrade.xlsx         only if grading.regrade_fraction in config.yaml is
                             above 0: a reshuffled subset to grade again days
                             later (this study uses the second grader instead)
  key.csv                    item_id -> question and condition. Don't open it
                             until grading is finished.

Each sheet has a cited_sources column that shows only the sources an answer
cites, so groundedness can be checked without reading all five passages.
sources_shown still holds everything the model was given.

Usage:
    python src/05_prepare_grading.py
"""

import argparse
import random
import re

import pandas as pd
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from common import (CONDITIONS, CORRECTNESS, GROUNDEDNESS, ensure_dir,
                    format_sheet, load_config, load_questions, read_jsonl)

SHEET_COLUMNS = ["item_id", "question", "gold_answer", "gold_passage", "answer",
                 "cited_sources", "sources_shown", "correctness", "groundedness",
                 "flag_ambiguous", "notes"]
WIDTHS = (9, 40, 35, 45, 50, 55, 60, 14, 14, 10, 30)
DROPDOWNS = {"correctness": CORRECTNESS, "groundedness": GROUNDEDNESS,
             "flag_ambiguous": ("yes",)}

# "[S2]", "[S1, S3]" or "[S1; S4]" in an answer
CITE_GROUP = re.compile(r"\[([^\[\]]*?\bS\d+[^\[\]]*)\]")
CITE_LABEL = re.compile(r"\bS(\d+)\b")


def sources_text(answer):
    if answer["condition"] != "rag":
        return "(none given)"
    # Re-read the source text from the prompt so the grader sees exactly what
    # the model saw.
    body = answer["prompt"].split("SOURCES:", 1)[1].split("QUESTION:", 1)[0]
    return body.strip()


def split_sources(sources):
    """Map each label ("S1") to its block of source text."""
    found = re.finditer(r"^\[(S\d+)\] .*?(?=^\[S\d+\] |\Z)", sources, re.S | re.M)
    return {m.group(1): m.group(0).strip() for m in found}


def cited_sources(answer):
    """Only the source blocks the answer cites, in the order it first cites them."""
    if answer["condition"] != "rag":
        return "(closed book: no sources were given)"
    labels = []
    for group in CITE_GROUP.findall(answer.get("answer") or ""):
        for number in CITE_LABEL.findall(group):
            if f"S{number}" not in labels:
                labels.append(f"S{number}")
    if not labels:
        return "(the answer cites no [S#] source)"
    blocks = split_sources(sources_text(answer))
    return "\n\n".join(blocks.get(label, f"[{label}] (no source with this label was given)")
                       for label in labels)


def write_sheet(df, path, rubric_note):
    with pd.ExcelWriter(path, engine="openpyxl") as xl:
        df[SHEET_COLUMNS].to_excel(xl, index=False, sheet_name="grade")
        ws = xl.sheets["grade"]
        format_sheet(ws, WIDTHS)
        n = len(df) + 1
        for name, values in DROPDOWNS.items():
            col = get_column_letter(SHEET_COLUMNS.index(name) + 1)
            dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"',
                                allow_blank=True)
            ws.add_data_validation(dv)
            dv.add(f"{col}2:{col}{n}")
        pd.DataFrame({"how to grade": [rubric_note]}).to_excel(
            xl, index=False, sheet_name="read_me")
        xl.sheets["read_me"].column_dimensions["A"].width = 100


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--force", action="store_true",
                    help="overwrite existing sheets (this erases grades in them)")
    args = ap.parse_args()
    cfg = load_config(args.config)
    g = cfg["grading"]
    out = ensure_dir(cfg["paths"]["grading"])

    if (out / "sheet_main.xlsx").exists() and not args.force:
        raise SystemExit("Grading sheets already exist. Rerunning would erase your "
                         "grades. Use --force only if you mean to start over.")

    questions = load_questions(cfg).set_index("question_id")
    answers = read_jsonl(cfg["paths"]["runs"] / "answers.jsonl")
    have = {(a["question_id"], a["condition"]) for a in answers}
    missing = [(q, c) for q in questions.index for c in CONDITIONS if (q, c) not in have]
    if missing:
        raise SystemExit(f"{len(missing)} answers missing, e.g. {missing[:3]}. "
                         "Finish step 4 first.")

    rng = random.Random(cfg["seed"] + 5)
    rng.shuffle(answers)
    rows, key = [], []
    for i, a in enumerate(answers, start=1):
        q = questions.loc[a["question_id"]]
        item_id = f"G{i:03d}"
        key.append({"item_id": item_id, "question_id": a["question_id"],
                    "condition": a["condition"]})
        rows.append({"item_id": item_id, "question": q["question"],
                     "gold_answer": q["gold_answer"], "gold_passage": q["gold_passage"],
                     "answer": a["answer"], "cited_sources": cited_sources(a),
                     "sources_shown": sources_text(a),
                     "correctness": "", "groundedness": "", "flag_ambiguous": "",
                     "notes": ""})
    main_df = pd.DataFrame(rows)
    pd.DataFrame(key).to_csv(out / "key.csv", index=False)

    note = ("Grade each row using docs/grading_rubric.md. correctness: correct, "
            "incorrect, or refusal. groundedness: grounded, misgrounded, ungrounded, "
            "or na (na only for refusals). cited_sources shows only the sources the "
            "answer cites; sources_shown has everything the model was given. Set "
            "flag_ambiguous to yes if the question or gold answer itself turns out "
            "to be unclear, and explain in notes.")
    write_sheet(main_df, out / "sheet_main.xlsx", note)

    written = [f"{len(main_df)} items to sheet_main.xlsx"]
    fraction = g.get("regrade_fraction") or 0
    if fraction > 0:
        n_regrade = max(1, round(len(main_df) * fraction))
        regrade = main_df.sample(n=n_regrade, random_state=cfg["seed"] + 6)
        write_sheet(regrade.sample(frac=1, random_state=cfg["seed"] + 7),
                    out / "sheet_regrade.xlsx",
                    note + " This is the regrade sheet: don't look at your first grades.")
        written.append(f"{n_regrade} to sheet_regrade.xlsx")

    n_second = min(g["second_grader_n"], len(main_df))
    second = main_df.sample(n=n_second, random_state=cfg["seed"] + 8)
    write_sheet(second, out / "sheet_second_grader.xlsx", note)
    written.append(f"{n_second} to sheet_second_grader.xlsx")
    print("Wrote " + ", ".join(written) + f" in {out}")


if __name__ == "__main__":
    main()
