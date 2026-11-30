"""Step 6: Analyze the human grades.

Follows the analysis plan in PREREGISTRATION.md:
  - Primary: hallucination rate with and without retrieval, compared on the
    same questions with an exact McNemar test, plus a paired bootstrap CI
    for the difference.
  - Secondary: rates by question type; retrieval hits vs. misses.
  - Reliability: agreement with the second grader (and with your own regrade,
    if config.yaml asks for one).
  - Sensitivity: primary result again without questions flagged as ambiguous.

The bootstrap resamples questions, not answers, because each question
appears once in each condition and the two answers are not independent.

Usage:
    python src/06_analyze.py
"""

import argparse
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd
from scipy.stats import binomtest, fisher_exact
from sklearn.metrics import cohen_kappa_score

from common import CONDITIONS, QUESTION_TYPES, ensure_dir, load_config
from grades import load_items, read_grades


# ---------- reshaping ----------

def to_wide(items):
    """One row per question with each condition's outcome side by side."""
    wide = items.pivot(index="question_id", columns="condition",
                       values=["hallucination", "correctness"])
    wide.columns = [f"{a}_{b}" for a, b in wide.columns]
    info = items.drop_duplicates("question_id").set_index("question_id")
    wide = wide.join(info[["question_type", "names_case"]])
    rag = items[items["condition"] == "rag"].set_index("question_id")
    wide["gold_retrieved"] = rag["gold_retrieved"].astype(bool)
    wide["flagged"] = items.groupby("question_id")["flag_ambiguous"].apply(
        lambda s: (s == "yes").any())
    for c in CONDITIONS:
        wide[f"hallucination_{c}"] = wide[f"hallucination_{c}"].astype(float)
        wide[f"correct_{c}"] = (wide[f"correctness_{c}"] == "correct").astype(float)
        wide[f"refusal_{c}"] = (wide[f"correctness_{c}"] == "refusal").astype(float)
    return wide.reset_index()


# ---------- statistics ----------

def boot_ci(values, rng, reps, level):
    """Percentile bootstrap CI for a mean, resampling questions."""
    v = np.asarray(values, dtype=float)
    if len(v) == 0:
        return (np.nan, np.nan)
    idx = rng.integers(0, len(v), size=(reps, len(v)))
    means = v[idx].mean(axis=1)
    a = (1 - level) / 2
    return tuple(np.quantile(means, [a, 1 - a]))


def mcnemar_exact(closed, rag):
    """Exact McNemar test: among questions where the two conditions disagree,
    is hallucination equally likely to fall on either side?"""
    closed, rag = np.asarray(closed, bool), np.asarray(rag, bool)
    b = int((closed & ~rag).sum())   # only closed book hallucinated
    c = int((~closed & rag).sum())   # only RAG hallucinated
    p = binomtest(b, b + c, 0.5).pvalue if b + c else 1.0
    return b, c, p


def kappa_report(main, other, label):
    merged = main.merge(other, on="item_id", suffixes=("_1", "_2"))
    out = {"comparison": label, "n": len(merged)}
    for col in ("correctness", "hallucination"):
        a, b = merged[f"{col}_1"].astype(str), merged[f"{col}_2"].astype(str)
        out[f"{col}_agreement"] = (a == b).mean()
        out[f"{col}_kappa"] = (cohen_kappa_score(a, b)
                               if len(set(a) | set(b)) > 1 else np.nan)
    return out


# ---------- output helpers ----------

def pct(x):
    return "n/a" if pd.isna(x) else f"{100 * x:.1f}%"


def ci_str(lo, hi):
    return "n/a" if pd.isna(lo) else f"[{100 * lo:.1f}, {100 * hi:.1f}]"


def md_table(df):
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in df.itertuples(index=False):
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    return "\n".join(lines)


def rate_rows(wide, groups, rng, reps, level):
    rows = []
    for name, sub in groups:
        for c in CONDITIONS:
            h = sub[f"hallucination_{c}"]
            lo, hi = boot_ci(h, rng, reps, level)
            rows.append({"group": name, "condition": c, "n": len(sub),
                         "hallucination": pct(h.mean()), "95% CI": ci_str(lo, hi),
                         "correct": pct(sub[f"correct_{c}"].mean()),
                         "refusal": pct(sub[f"refusal_{c}"].mean())})
    return pd.DataFrame(rows)


def paired(wide, outcome, rng, reps, level):
    """RAG vs. closed book on one binary outcome per question: rates, the paired
    difference with a bootstrap CI over questions, and the exact McNemar test."""
    closed, rag = wide[f"{outcome}_closed_book"], wide[f"{outcome}_rag"]
    d = rag - closed
    lo, hi = boot_ci(d, rng, reps, level)
    b, c, p = mcnemar_exact(closed, rag)
    return {"n_questions": len(wide),
            "closed_book_rate": closed.mean(), "rag_rate": rag.mean(),
            "difference": d.mean(), "diff_ci": (lo, hi),
            "only_closed_book": b, "only_rag": c, "p_value": p}


def primary(wide, rng, reps, level):
    return paired(wide, "hallucination", rng, reps, level)


COLORS = {"closed_book": "#2a78d6", "rag": "#eb6834"}  # validated categorical pair
SURFACE, INK, INK_2 = "#fcfcfb", "#0b0b0b", "#52514e"


def plot_by_type(wide, rng, reps, level, path):
    groups = [("all", wide)] + [(t, wide[wide["question_type"] == t])
                                for t in QUESTION_TYPES]
    x = np.arange(len(groups))
    width = 0.36
    fig, ax = plt.subplots(figsize=(7.5, 4.2), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    for j, (c, label) in enumerate((("closed_book", "Closed book"), ("rag", "RAG"))):
        means, errs = [], [[], []]
        for _, sub in groups:
            h = sub[f"hallucination_{c}"]
            m = h.mean() if len(h) else np.nan
            lo, hi = boot_ci(h, rng, reps, level)
            means.append(m)
            errs[0].append(m - lo if len(h) else 0)
            errs[1].append(hi - m if len(h) else 0)
        ax.bar(x + (j - 0.5) * width, means, width, label=label, color=COLORS[c],
               edgecolor=SURFACE, linewidth=1.5, zorder=2)  # surface edge = gap between bars
        ax.errorbar(x + (j - 0.5) * width, means, yerr=errs, fmt="none",
                    ecolor=INK_2, elinewidth=1, capsize=3, zorder=3)
    ax.set_xticks(x, [f"{name.replace('_', ' ')}\n(n={len(sub)})" for name, sub in groups],
                  color=INK)
    ax.set_ylim(0, 1)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
    ax.tick_params(colors=INK_2, length=0)
    ax.grid(axis="y", color="#e4e3df", linewidth=0.8, zorder=0)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(INK_2)
    ax.set_ylabel("Share of answers that hallucinated", color=INK_2)
    fig.suptitle("Hallucination rate by question type", x=0.02, ha="left",
                 color=INK, fontsize=12, fontweight="bold")
    ax.set_title(f"Error bars: {int(level * 100)}% bootstrap CI, resampling questions",
                 loc="left", color=INK_2, fontsize=9)
    fig.legend(loc="upper right", ncol=2, frameon=False, labelcolor=INK,
               bbox_to_anchor=(0.98, 0.98))
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=None)
    args = ap.parse_args()
    cfg = load_config(args.config)
    reps, level = cfg["analysis"]["bootstrap_reps"], cfg["analysis"]["ci_level"]
    rng = np.random.default_rng(cfg["seed"])
    out = ensure_dir(cfg["paths"]["results"])

    meta = json.loads((cfg["paths"]["runs"] / "run_meta.json").read_text())
    items, grades = load_items(cfg)
    wide = to_wide(items)
    items.to_csv(out / "item_level.csv", index=False)
    wide.to_csv(out / "question_level.csv", index=False)

    lines = []
    if meta["provider"] == "mock":
        lines += ["> **WARNING: these numbers come from the mock model and synthetic "
                  "grades used to test the code. They are not results.**", ""]
    lines += ["# Results", "",
              f"Model: `{meta['model']}` ({meta['provider']}). Retriever: "
              f"`{meta['index_settings']['retriever']}`, top {meta['index_settings']['top_k']}. "
              f"Questions: {len(wide)}. Answers graded: {len(items)}.", ""]

    # Primary analysis
    pr = primary(wide, rng, reps, level)
    lines += ["## Primary analysis: hallucination with vs. without retrieval", "",
              md_table(pd.DataFrame([{
                  "closed book": pct(pr["closed_book_rate"]),
                  "RAG": pct(pr["rag_rate"]),
                  "difference (RAG - closed)": pct(pr["difference"]),
                  "95% CI (paired bootstrap)": ci_str(*pr["diff_ci"]),
                  "only closed book hallucinated": pr["only_closed_book"],
                  "only RAG hallucinated": pr["only_rag"],
                  "exact McNemar p": f"{pr['p_value']:.3f}"}])), ""]

    # H4: correct answers, so that refusing everything can't look like success
    co = paired(wide, "correct", rng, reps, level)
    lines += ["## Correct answers with vs. without retrieval (H4)", "",
              "A refusal is never a hallucination, so a model that always says \"I don't know\" "
              "would score perfectly above. This checks whether retrieval also produces more "
              "correct answers.", "",
              md_table(pd.DataFrame([{
                  "closed book": pct(co["closed_book_rate"]),
                  "RAG": pct(co["rag_rate"]),
                  "difference (RAG - closed)": pct(co["difference"]),
                  "95% CI (paired bootstrap)": ci_str(*co["diff_ci"]),
                  "only closed book correct": co["only_closed_book"],
                  "only RAG correct": co["only_rag"],
                  "exact McNemar p": f"{co['p_value']:.3f}"}])), ""]

    # By question type
    groups = [("all", wide)] + [(t, wide[wide["question_type"] == t])
                                for t in QUESTION_TYPES]
    lines += ["## By question type", "", md_table(rate_rows(wide, groups, rng, reps, level)), ""]

    # Retrieval
    lines += ["## Retrieval", ""]
    ret_rows = []
    for name, sub in [("all", wide)] + [(f"names_case = {v}", wide[wide["names_case"] == v])
                                        for v in ("yes", "no")]:
        lo, hi = boot_ci(sub["gold_retrieved"].astype(float), rng, reps, level)
        ret_rows.append({"questions": name, "n": len(sub),
                         "gold opinion retrieved": pct(sub["gold_retrieved"].mean()),
                         "95% CI": ci_str(lo, hi)})
    lines += [md_table(pd.DataFrame(ret_rows)), ""]
    hit, miss = wide[wide["gold_retrieved"]], wide[~wide["gold_retrieved"]]
    row = {"RAG hallucination when gold retrieved": f"{pct(hit['hallucination_rag'].mean())} (n={len(hit)})",
           "when gold missed": f"{pct(miss['hallucination_rag'].mean())} (n={len(miss)})"}
    if len(hit) and len(miss):
        table = [[int(hit["hallucination_rag"].sum()), int(len(hit) - hit["hallucination_rag"].sum())],
                 [int(miss["hallucination_rag"].sum()), int(len(miss) - miss["hallucination_rag"].sum())]]
        row["Fisher exact p"] = f"{fisher_exact(table)[1]:.3f}"
    lines += [md_table(pd.DataFrame([row])), ""]

    # Reliability
    lines += ["## Grading reliability", ""]
    reliability, skipped = [], []
    main_g = grades[["item_id", "correctness", "hallucination"]]
    sheets = [("sheet_second_grader.xlsx", "second grader")]
    if (cfg["grading"].get("regrade_fraction") or 0) > 0:
        sheets.insert(0, ("sheet_regrade.xlsx", "self, regraded later"))
    for fname, label in sheets:
        path = cfg["paths"]["grading"] / fname
        other = read_grades(path, require_complete=False) if path.exists() else None
        if other is None:
            skipped.append(f"- {label}: not graded yet, skipped.")
            continue
        reliability.append(kappa_report(main_g, other[["item_id", "correctness",
                                                       "hallucination"]], label))
    if reliability:
        rel = pd.DataFrame(reliability)
        for col in rel.columns:
            if col.endswith("agreement"):
                rel[col] = rel[col].map(pct)
            elif col.endswith("kappa"):
                rel[col] = rel[col].map(lambda k: "n/a" if pd.isna(k) else f"{k:.2f}")
        rel.columns = [c.replace("_", " ") for c in rel.columns]
        lines += [md_table(rel), ""]
    if skipped:
        lines += skipped + [""]

    # Sensitivity
    flagged = int(wide["flagged"].sum())
    lines += ["## Sensitivity: excluding questions flagged as ambiguous", ""]
    if flagged:
        s = primary(wide[~wide["flagged"]], rng, reps, level)
        lines += [f"{flagged} question(s) flagged. Without them: closed book "
                  f"{pct(s['closed_book_rate'])}, RAG {pct(s['rag_rate'])}, difference "
                  f"{pct(s['difference'])} {ci_str(*s['diff_ci'])}, exact McNemar "
                  f"p = {s['p_value']:.3f} (n = {s['n_questions']})."]
    else:
        lines.append("No questions were flagged, so this is identical to the primary analysis.")
    lines.append("")

    plot_by_type(wide, rng, reps, level, out / "hallucination_by_type.png")
    lines += ["![Hallucination by question type](hallucination_by_type.png)", ""]

    (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\nSaved results to {out}")


if __name__ == "__main__":
    main()
