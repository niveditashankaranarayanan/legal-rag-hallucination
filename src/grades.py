"""Loading and checking the human grades (used by steps 6 and 7)."""

import pandas as pd

from common import (CORRECTNESS, GROUNDEDNESS, is_hallucination, load_questions,
                    read_jsonl)


def read_grades(path, require_complete=True):
    """Read a grading sheet and check every label against the rubric."""
    df = pd.read_excel(path, sheet_name="grade", dtype=str).fillna("")
    for col in ("correctness", "groundedness", "flag_ambiguous"):
        df[col] = df[col].str.strip().str.lower()
    blank = df.loc[(df["correctness"] == "") | (df["groundedness"] == ""), "item_id"]
    if len(blank):
        if require_complete:
            raise SystemExit(f"{path.name}: {len(blank)} rows not graded yet, "
                             f"e.g. {blank.tolist()[:5]}")
        return None
    problems = []
    bad = df.loc[~df["correctness"].isin(CORRECTNESS), "item_id"].tolist()
    if bad:
        problems.append(f"invalid correctness label: {bad}")
    bad = df.loc[~df["groundedness"].isin(GROUNDEDNESS), "item_id"].tolist()
    if bad:
        problems.append(f"invalid groundedness label: {bad}")
    refusal = df["correctness"] == "refusal"
    bad = df.loc[refusal != (df["groundedness"] == "na"), "item_id"].tolist()
    if bad:
        problems.append(f"'na' groundedness must go with (and only with) refusals: {bad}")
    if problems:
        raise SystemExit(f"{path.name}:\n  " + "\n  ".join(problems))
    df["hallucination"] = [is_hallucination(c, g)
                           for c, g in zip(df["correctness"], df["groundedness"])]
    return df


def load_items(cfg):
    p = cfg["paths"]
    key = pd.read_csv(p["grading"] / "key.csv", dtype=str)
    grades = read_grades(p["grading"] / "sheet_main.xlsx")
    questions = load_questions(cfg)
    answers = pd.DataFrame(read_jsonl(p["runs"] / "answers.jsonl"))
    items = (key.merge(grades[["item_id", "correctness", "groundedness",
                               "flag_ambiguous", "hallucination"]], on="item_id")
                .merge(questions[["question_id", "question_type", "names_case"]],
                       on="question_id")
                .merge(answers[["question_id", "condition", "gold_retrieved", "answer"]],
                       on=["question_id", "condition"]))
    if len(items) != len(key):
        raise SystemExit("Grades, key, and answers don't line up. Check item_ids.")
    return items, grades
