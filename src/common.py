"""Shared helpers: config loading, file I/O, hashing, and label definitions."""

import hashlib
import json
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent

QUESTION_TYPES = ("factual", "holding", "false_premise")
CONDITIONS = ("closed_book", "rag")

# Grading labels (see docs/grading_rubric.md)
CORRECTNESS = ("correct", "incorrect", "refusal")
GROUNDEDNESS = ("grounded", "misgrounded", "ungrounded", "na")


def load_env(path=REPO_ROOT / ".env"):
    """Read API keys from a .env file (KEY=value per line) into the environment,
    without overriding anything already set. .env is in .gitignore, so keys
    stay out of the repository and out of your shell history."""
    import os
    path = Path(path)
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():  # -sig: Notepad may add a BOM
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def load_config(path=None):
    """Load config.yaml and turn every entry under `paths` into an absolute Path.
    Relative paths are resolved against the folder the config file lives in,
    so tests can point a config at a temporary directory."""
    load_env()
    path = Path(path) if path else REPO_ROOT / "config.yaml"
    cfg = yaml.safe_load(path.read_text())
    base = path.resolve().parent
    cfg["paths"] = {k: (base / v).resolve() for k, v in cfg["paths"].items()}
    cfg["_config_path"] = path.resolve()
    return cfg


def ensure_dir(path):
    Path(path).mkdir(parents=True, exist_ok=True)
    return Path(path)


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def append_jsonl(path, row):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def is_hallucination(correctness, groundedness):
    """Adapted from Magesh et al. (2025): an answer hallucinates if it states
    something false, or claims a source supports a statement it doesn't."""
    return correctness == "incorrect" or groundedness == "misgrounded"


def load_questions(cfg):
    """Read and validate data/benchmark/questions.csv. Fails loudly with a list
    of problems rather than letting a typo quietly drop a question."""
    import pandas as pd

    path = cfg["paths"]["benchmark"] / "questions.csv"
    try:
        q = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except UnicodeDecodeError:
        # Excel on Windows saves plain "CSV" in cp1252; legal text often has
        # section symbols and curly quotes that need the right decoding.
        q = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="cp1252")
    required = ["question_id", "question_type", "names_case", "question",
                "gold_answer", "gold_cluster_id", "gold_passage"]
    missing = [c for c in required if c not in q.columns]
    if missing:
        raise SystemExit(f"{path} is missing columns: {missing}")
    q = q[q["question_id"].str.strip() != ""].copy()
    if q.empty:
        raise SystemExit(f"No questions in {path}. See docs/writing_questions.md.")
    for col in q.columns:
        q[col] = q[col].str.strip()
    q["question_type"] = q["question_type"].str.lower()
    q["names_case"] = q["names_case"].str.lower()

    problems = []
    dup = q["question_id"][q["question_id"].duplicated()].tolist()
    if dup:
        problems.append(f"duplicate question_id: {dup}")
    bad_type = q.loc[~q["question_type"].isin(QUESTION_TYPES), "question_id"].tolist()
    if bad_type:
        problems.append(f"question_type must be one of {QUESTION_TYPES}: {bad_type}")
    bad_names = q.loc[~q["names_case"].isin(("yes", "no")), "question_id"].tolist()
    if bad_names:
        problems.append(f"names_case must be yes or no: {bad_names}")
    for col in ("question", "gold_answer", "gold_passage", "gold_cluster_id"):
        empty = q.loc[q[col] == "", "question_id"].tolist()
        if empty:
            problems.append(f"empty {col}: {empty}")
    bad_id = q.loc[~q["gold_cluster_id"].str.fullmatch(r"\d+"), "question_id"].tolist()
    if bad_id:
        problems.append(f"gold_cluster_id must be a number: {bad_id}")
    if problems:
        raise SystemExit("Problems in questions.csv:\n  " + "\n  ".join(problems))
    q["gold_cluster_id"] = q["gold_cluster_id"].astype(int)
    return q.reset_index(drop=True)


def prereg_is_frozen(path):
    import re
    return bool(re.search(r"(?im)^status:\s*frozen\b", Path(path).read_text(encoding="utf-8")))


def format_sheet(ws, widths, wrap=True):
    """Set column widths and wrap text so long answers are readable in Excel."""
    from openpyxl.styles import Alignment
    from openpyxl.utils import get_column_letter

    for i, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width
    if wrap:
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "B2"
