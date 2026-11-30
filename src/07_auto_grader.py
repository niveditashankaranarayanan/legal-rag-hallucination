"""Step 7: Can grading be automated?

Human grading doesn't scale, so this step tests two automated graders
against your human grades:

  A. LLM-as-judge: a language model grades each answer with the same rubric.
  B. A simple supervised classifier: logistic regression on interpretable
     features (similarity to the gold answer and passage, citation counts,
     refusal phrases, whether retrieval found the right opinion).

The classifier is evaluated with cross-validation grouped by question, so
the two answers to one question never sit on both sides of a split.

Usage:
    python src/07_auto_grader.py
    python src/07_auto_grader.py --skip-llm-judge   # classifier only, no API calls
"""

import argparse
import json
import re

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, cohen_kappa_score,
                             precision_recall_fscore_support)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import prompts
from common import (CORRECTNESS, GROUNDEDNESS, append_jsonl, ensure_dir,
                    is_hallucination, load_config, load_questions, read_jsonl)
from grades import load_items

REFUSAL = re.compile(r"\b(?:don't|do not) know\b|\bunable to\b|\bcannot (?:determine|find|answer)\b"
                     r"|\bnot (?:provided|contained|addressed|available) in\b", re.I)
CITATION = re.compile(r"\[S\d+\]|\bv\.\s|\bMatter of\b")


def sources_for(answer_row):
    if answer_row["condition"] != "rag":
        return "(none)"
    return answer_row["prompt"].split("SOURCES:", 1)[1].split("QUESTION:", 1)[0].strip()


# ---------- A. LLM-as-judge ----------

def parse_judgment(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        out = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    c = str(out.get("correctness", "")).lower().strip()
    g = str(out.get("groundedness", "")).lower().strip()
    if c not in CORRECTNESS or g not in GROUNDEDNESS:
        return None
    return {"correctness": c, "groundedness": g, "reason": out.get("reason", "")}


def run_llm_judge(cfg, df):
    from llm import get_llm
    judge = get_llm(cfg["judge"])
    cache_path = cfg["paths"]["runs"] / "judge.jsonl"
    cache = {r["item_id"]: r for r in read_jsonl(cache_path)} if cache_path.exists() else {}
    todo = df[~df["item_id"].isin(cache)]
    print(f"LLM judge: {len(todo)} items to grade ({len(cache)} cached)")
    for n, row in enumerate(todo.itertuples(), start=1):
        prompt = prompts.JUDGE.format(question=row.question, gold_answer=row.gold_answer,
                                      gold_passage=row.gold_passage, sources=row.sources,
                                      answer=row.answer)
        try:
            text, _ = judge.generate(prompt)
        except Exception as e:  # noqa: BLE001
            raise SystemExit(
                f"Stopped at {row.item_id}: {e}\nJudgments so far are saved. If the "
                f"error says RESOURCE_EXHAUSTED, rerun after midnight Pacific time, or "
                f"use --skip-llm-judge for the classifier only.")
        rec = {"item_id": row.item_id, "raw": text, "parsed": parse_judgment(text),
               "provider": judge.provider, "model": judge.model}
        append_jsonl(cache_path, rec)
        cache[row.item_id] = rec
        if n % 20 == 0:
            print(f"  {n}/{len(todo)}")
    parsed = {k: v["parsed"] for k, v in cache.items()}
    df = df.copy()
    df["judge_correctness"] = df["item_id"].map(lambda i: (parsed.get(i) or {}).get("correctness"))
    df["judge_groundedness"] = df["item_id"].map(lambda i: (parsed.get(i) or {}).get("groundedness"))
    df["judge_hallucination"] = pd.Series(
        [None if c is None else is_hallucination(c, g)
         for c, g in zip(df["judge_correctness"], df["judge_groundedness"])],
        index=df.index, dtype=object)
    return df, judge


# ---------- B. feature-based classifier ----------

def build_features(df, chunk_text):
    """Interpretable features only, so every coefficient can be explained."""
    corpus = (df["answer"].tolist() + df["gold_answer"].tolist()
              + df["gold_passage"].tolist() + list(chunk_text.values()))
    tfidf = TfidfVectorizer(stop_words="english", sublinear_tf=True).fit(corpus)

    def cos(a, b):
        va, vb = tfidf.transform(a), tfidf.transform(b)
        return np.asarray(va.multiply(vb).sum(axis=1)).ravel()  # rows are L2-normalized

    feats = pd.DataFrame(index=df.index)
    feats["sim_gold_answer"] = cos(df["answer"], df["gold_answer"])
    feats["sim_gold_passage"] = cos(df["answer"], df["gold_passage"])
    max_src = []
    for row in df.itertuples():
        texts = [chunk_text[r["chunk_id"]] for r in (row.retrieved or [])
                 if r["chunk_id"] in chunk_text]
        max_src.append(cos([row.answer] * len(texts), texts).max() if texts else 0.0)
    feats["sim_best_source"] = max_src
    feats["refusal_phrase"] = df["answer"].str.contains(REFUSAL).astype(float)
    feats["n_citations"] = df["answer"].str.count(CITATION).astype(float)
    feats["log_words"] = np.log1p(df["answer"].str.split().str.len().fillna(0))
    feats["is_rag"] = (df["condition"] == "rag").astype(float)
    feats["gold_retrieved"] = df["gold_retrieved"].map(lambda v: 1.0 if v is True else 0.0)
    return feats


def run_classifier(df, feats, seed):
    y = df["hallucination"].astype(int).to_numpy()
    groups = df["question_id"].to_numpy()
    if y.min() == y.max():
        return None, None, "All human labels are the same class; nothing to learn."
    n_splits = min(5, len(np.unique(groups)))
    model = make_pipeline(StandardScaler(),
                          LogisticRegression(class_weight="balanced", max_iter=1000,
                                             random_state=seed))
    oof = np.full(len(y), -1)
    for train, test in GroupKFold(n_splits=n_splits).split(feats, y, groups):
        if len(np.unique(y[train])) < 2:
            return None, None, "A training fold had only one class; too few hallucinations."
        model.fit(feats.iloc[train], y[train])
        oof[test] = model.predict(feats.iloc[test])
    model.fit(feats, y)
    coefs = pd.DataFrame({"feature": feats.columns,
                          "standardized coefficient": model[-1].coef_[0]})
    coefs = coefs.reindex(coefs["standardized coefficient"].abs()
                          .sort_values(ascending=False).index)
    return oof.astype(bool), coefs, None


# ---------- reporting ----------

def binary_metrics(human, pred, label):
    p, r, f, _ = precision_recall_fscore_support(human, pred, average="binary",
                                                 pos_label=True, zero_division=0)
    k = cohen_kappa_score(human, pred) if len(set(human) | set(pred)) > 1 else np.nan
    return {"grader": label, "n": len(human),
            "accuracy": f"{accuracy_score(human, pred):.2f}",
            "kappa": "n/a" if pd.isna(k) else f"{k:.2f}",
            "precision": f"{p:.2f}", "recall": f"{r:.2f}", "F1": f"{f:.2f}"}


def md_table(df):
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(v) for v in row) + " |"
              for row in df.itertuples(index=False)]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    ap.add_argument("--skip-llm-judge", action="store_true")
    args = ap.parse_args()
    cfg = load_config(args.config)
    out = ensure_dir(cfg["paths"]["results"])

    items, _ = load_items(cfg)
    questions = load_questions(cfg)[["question_id", "question", "gold_answer", "gold_passage"]]
    answers = pd.DataFrame(read_jsonl(cfg["paths"]["runs"] / "answers.jsonl"))
    answers["sources"] = answers.apply(sources_for, axis=1)
    df = (items.drop(columns=["answer", "gold_retrieved"])
               .merge(questions, on="question_id")
               .merge(answers[["question_id", "condition", "answer", "sources",
                               "retrieved", "gold_retrieved"]],
                      on=["question_id", "condition"]))
    human = df["hallucination"].astype(bool)
    base = max(human.mean(), 1 - human.mean())

    header = ["# Can grading be automated?", "",
              f"{len(df)} human-graded answers; {human.mean():.0%} hallucinated. "
              f"A grader that always guesses the majority class would be {base:.0%} accurate, "
              f"so accuracy alone is not informative; kappa corrects for chance.", ""]
    lines, metrics = [], []

    if not args.skip_llm_judge:
        df, judge = run_llm_judge(cfg, df)
        ok = df["judge_hallucination"].notna()
        failed = int((~ok).sum())
        metrics.append(binary_metrics(human[ok].tolist(),
                                      df.loc[ok, "judge_hallucination"].astype(bool).tolist(),
                                      f"LLM judge ({judge.model})"))
        corr = df.loc[ok]
        kc = cohen_kappa_score(corr["correctness"], corr["judge_correctness"])
        lines += [f"LLM judge: {failed} unparseable responses excluded. "
                  f"Agreement with human correctness labels (3 classes): "
                  f"{(corr['correctness'] == corr['judge_correctness']).mean():.0%}, "
                  f"kappa {kc:.2f}.", "",
                  "Confusion matrix (rows = human, columns = LLM judge):", "",
                  md_table(pd.crosstab(corr["correctness"], corr["judge_correctness"])
                           .reset_index()), ""]
        if judge.model == cfg["llm"]["model"]:
            lines += ["Note: the judge is the same model as the one being evaluated, "
                      "which may bias it toward its own answers.", ""]

    chunk_text = {c["chunk_id"]: c["text"]
                  for c in read_jsonl(cfg["paths"]["processed"] / "chunks.jsonl")}
    feats = build_features(df, chunk_text)
    pred, coefs, problem = run_classifier(df, feats, cfg["seed"])
    if problem:
        lines += [f"Classifier skipped: {problem}", ""]
    else:
        df["classifier_hallucination"] = pred
        metrics.append(binary_metrics(human.tolist(), pred.tolist(),
                                      "Logistic regression (grouped CV)"))
        coefs["standardized coefficient"] = coefs["standardized coefficient"].map(
            lambda v: f"{v:+.2f}")
        lines += ["Classifier coefficients (fit on all data; positive = more "
                  "likely hallucination):", "", md_table(coefs), ""]

    if metrics:
        header += ["## Agreement with human hallucination labels", "",
                   md_table(pd.DataFrame(metrics)), "", "## Details", ""]
    meta = json.loads((cfg["paths"]["runs"] / "run_meta.json").read_text())
    if meta["provider"] == "mock" or cfg["judge"]["provider"] == "mock":
        header = ["> **WARNING: mock model and synthetic grades used to test the code. "
                  "These are not results.**", ""] + header
    lines = header + lines
    df.drop(columns=["retrieved", "sources"]).to_csv(out / "auto_grader_items.csv", index=False)
    (out / "auto_grader.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
