"""Step 8 (after grading): pull real examples for the memo's error analysis.

Reads your graded sheet and writes results/error_examples.md, grouping
answers into the failure patterns the study is about. Nothing here is a
statistical test; it only helps you find concrete cases to describe. Read
each example in full before quoting it, and pick the ones that teach the
most, not the most dramatic.

Usage:
    python src/08_error_examples.py            # up to 4 examples per pattern
    python src/08_error_examples.py --per 6
"""

import argparse

import pandas as pd

from common import ensure_dir, load_config, load_questions, read_jsonl
from grades import load_items

PATTERNS = [
    ("rag_wrong_with_gold",
     "RAG had the right opinion in its sources and still hallucinated",
     lambda d: (d.condition == "rag") & d.gold_retrieved.eq(True) & d.hallucination),
    ("rag_wrong_without_gold",
     "RAG hallucinated when retrieval missed the opinion",
     lambda d: (d.condition == "rag") & d.gold_retrieved.eq(False) & d.hallucination),
    ("misgrounded",
     "An answer cited a source for a claim that source doesn't support",
     lambda d: d.groundedness == "misgrounded"),
    ("false_premise_accepted",
     "The model went along with a false premise",
     lambda d: (d.question_type == "false_premise") & (d.correctness == "incorrect")),
    ("closed_book_confident",
     "Closed book answered confidently and was wrong (no refusal)",
     lambda d: (d.condition == "closed_book") & (d.correctness == "incorrect")),
    ("good_refusals",
     "The model said it didn't know (refusals)",
     lambda d: d.correctness == "refusal"),
    ("flagged",
     "Items you flagged as ambiguous",
     lambda d: d.flag_ambiguous == "yes"),
]


def shorten(text, words=120):
    parts = str(text or "").split()
    return " ".join(parts[:words]) + (" ..." if len(parts) > words else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--per", type=int, default=4, help="examples per pattern")
    args = ap.parse_args()
    cfg = load_config(args.config)
    p = cfg["paths"]

    items, grades = load_items(cfg)
    items = items.merge(grades[["item_id", "notes"]], on="item_id", how="left")
    questions = load_questions(cfg).set_index("question_id")
    answers = {(a["question_id"], a["condition"]): a
               for a in read_jsonl(p["runs"] / "answers.jsonl")}
    items["gold_retrieved"] = items["gold_retrieved"].map(
        lambda v: None if pd.isna(v) else bool(v))

    lines = ["# Error analysis examples", "",
             "Pulled from your grades to help write the error analysis. Counts are "
             "descriptive; the tests are in summary.md.", ""]
    for key, title, rule in PATTERNS:
        hits = items[rule(items).fillna(False).astype(bool)].sort_values("question_id")
        lines += [f"## {title} ({len(hits)})", ""]
        if hits.empty:
            lines += ["None.", ""]
            continue
        for row in hits.head(args.per).itertuples():
            q = questions.loc[row.question_id]
            a = answers[(row.question_id, row.condition)]
            cited = ", ".join(f"{r['label']} {r['case_name']}" for r in a.get("retrieved") or [])
            lines += [f"### {row.question_id} ({row.condition}), item {row.item_id}", "",
                      f"- Type: {row.question_type}; names the case: {row.names_case}; "
                      f"grades: {row.correctness} / {row.groundedness}"
                      + (f"; gold opinion retrieved: {row.gold_retrieved}"
                         if row.condition == "rag" else ""),
                      f"- Question: {q['question']}",
                      f"- Gold answer: {q['gold_answer']}",
                      f"- Model answer: {shorten(a['answer'])}"]
            if cited:
                lines.append(f"- Sources given: {cited}")
            if str(row.notes or "").strip():
                lines.append(f"- Your note: {row.notes}")
            lines.append("")
        if len(hits) > args.per:
            lines += [f"{len(hits) - args.per} more in results/item_level.csv.", ""]

    out = ensure_dir(p["results"]) / "error_examples.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
