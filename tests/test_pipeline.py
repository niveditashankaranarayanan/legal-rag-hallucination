"""Tests for the pipeline.

Unit tests cover the pieces most likely to break quietly (HTML cleanup,
search paging and date filtering, chunking, the McNemar test). The end-to-end
test runs steps 2 to 7 on a small synthetic corpus with the mock model and
made-up grades, in a temporary folder. It checks that the code runs and the
outputs are wired together; its numbers mean nothing.

Run with:  pytest -q
"""

import importlib.util
import json
import random
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))


def load_step(filename):
    spec = importlib.util.spec_from_file_location(filename[:-3], SRC / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------- unit tests ----------

def test_html_to_text_keeps_paragraphs():
    from courtlistener import html_to_text
    html = "<div><p>ORDERED that the judgment is <i>affirmed</i>.</p><p>Second   para.</p></div>"
    assert html_to_text(html) == "ORDERED that the judgment is affirmed.\nSecond para."


def test_search_follows_cursor_and_drops_out_of_window():
    import courtlistener as collect
    pages = {
        "first": {"results": [
            {"cluster_id": 1, "caseName": "A v B", "dateFiled": "2026-06-01",
             "absolute_url": "/opinion/1/a-v-b/", "opinions": [{"id": 11, "type": "lead-opinion"}]},
            {"cluster_id": 2, "caseName": "C v D", "dateFiled": "2025-01-01",
             "absolute_url": "/opinion/2/c-v-d/", "opinions": [{"id": 21}]},
        ], "next": "page2"},
        "page2": {"results": [
            {"cluster_id": 3, "caseName": "E v F", "dateFiled": "2026-07-15T00:00:00",
             "absolute_url": "/opinion/3/e-v-f/", "opinions": [{"id": 31}]},
        ], "next": None},
    }
    calls = []

    def fake_get(url, params=None):
        calls.append((url, params))
        return pages["first"] if params else pages[url]

    hits = collect.search_clusters(fake_get, "nyappdiv", "2026-05-01", "2026-10-31", cap=10)
    assert [h["cluster_id"] for h in hits] == [1, 3]
    assert hits[1]["date_filed"] == "2026-07-15"
    assert calls[0][1]["q"] == "dateFiled:[2026-05-01 TO 2026-10-31]"
    assert calls[1] == ("page2", None)


def test_chunks_overlap_and_cover_text():
    from retrieval import chunk_opinion
    op = {"cluster_id": 9, "case_name": "X v Y", "date_filed": "2026-06-01",
          "text": " ".join(f"w{i}" for i in range(600))}
    chunks = chunk_opinion(op, chunk_words=250, overlap=50)
    assert [c["chunk_id"] for c in chunks] == ["9-0", "9-1", "9-2"]
    assert chunks[1]["text"].split()[0] == "w200"
    assert chunks[-1]["text"].split()[-1] == "w599"
    assert chunks[0]["index_text"].startswith("X v Y (2026-06-01)")


def test_mcnemar_counts_discordant_pairs():
    analyze = load_step("06_analyze.py")
    b, c, p = analyze.mcnemar_exact([1, 1, 1, 0, 0], [0, 0, 1, 0, 1])
    assert (b, c) == (2, 1)
    assert p == pytest.approx(1.0)
    assert analyze.mcnemar_exact([0, 0], [0, 0]) == (0, 0, 1.0)


def test_hallucination_definition():
    from common import is_hallucination
    assert is_hallucination("incorrect", "grounded")
    assert is_hallucination("correct", "misgrounded")
    assert not is_hallucination("correct", "ungrounded")
    assert not is_hallucination("refusal", "na")


def test_judge_parser():
    auto = load_step("07_auto_grader.py")
    ok = auto.parse_judgment('Here: {"correctness": "Correct", "groundedness": "grounded", "reason": "x"}')
    assert ok["correctness"] == "correct"
    assert auto.parse_judgment('{"correctness": "maybe", "groundedness": "na"}') is None
    assert auto.parse_judgment("no json") is None


# ---------- end-to-end test on synthetic data ----------

OUTCOMES = ["affirmed", "reversed", "modified"]
COUNTIES = ["Kings", "Queens", "Bronx", "Nassau", "Suffolk", "Westchester"]
TOPICS = ["a slip and fall in a supermarket", "a breach of a commercial lease",
          "a denied motion to suppress evidence", "a custody modification",
          "a medical malpractice claim", "an insurance coverage dispute"]


def synthetic_opinions(n=30):
    rng = random.Random(0)
    ops = []
    for i in range(n):
        name = f"Synthetic Party {i} v Example Corp {i}"
        outcome, county, topic = OUTCOMES[i % 3], COUNTIES[i % 6], TOPICS[i % 6]
        filler = " ".join(rng.choice(["the", "court", "record", "evidence", "motion",
                                      "plaintiff", "defendant", "appeal", "claim",
                                      "trial", "ruling", "statute"]) for _ in range(420))
        text = (f"Appeal in {name}, arising from {topic}, from an order of the Supreme "
                f"Court, {county} County. {filler} ORDERED that the order is {outcome}.")
        ops.append({"cluster_id": 1000 + i, "case_name": name, "date_filed": "2026-06-01",
                    "docket_number": f"2026-{i:05d}", "court_id": "nyappdiv",
                    "url": f"https://example.org/{i}", "text": text,
                    "n_words": len(text.split())})
    return ops


def synthetic_questions(ops):
    rows = []
    for i, op in enumerate(ops[:12]):
        qtype = ("factual", "holding", "false_premise")[i % 3]
        outcome = OUTCOMES[i % 3]
        names = "yes" if i % 2 == 0 else "no"
        subject = op["case_name"] if names == "yes" else f"the 2026 {COUNTIES[i % 6]} County appeal about {TOPICS[i % 6]}"
        question = {"factual": f"In {subject}, which county did the appeal come from?",
                    "holding": f"In {subject}, what did the court do with the order?",
                    "false_premise": f"Why did the court dismiss the appeal in {subject}?"}[qtype]
        rows.append({"question_id": f"Q{i + 1:02d}", "question_type": qtype,
                     "names_case": names, "question": question,
                     "gold_answer": f"The order was {outcome}.",
                     "gold_cluster_id": op["cluster_id"],
                     "gold_passage": f"ORDERED that the order is {outcome}.",
                     "false_premise_note": "The appeal was not dismissed." if qtype == "false_premise" else "",
                     "notes": ""})
    return pd.DataFrame(rows)


def test_cited_sources_shows_only_what_the_answer_cites():
    grading = load_step("05_prepare_grading.py")
    sources = ("[S1] A v B (2026-06-01)\nFirst source text.\n\n"
               "[S2] C v D (2026-07-01)\nSecond source text.\n\n"
               "[S3] E v F (2026-08-01)\nThird source text.")
    answer = {"condition": "rag",
              "prompt": f"Answer using only the sources below.\n\nSOURCES:\n{sources}\n\nQUESTION: q",
              "answer": "It affirmed [S2] and noted the earlier ruling [S1, S2]. See also [S7]."}
    out = grading.cited_sources(answer)
    assert out.index("[S2] C v D") < out.index("[S1] A v B")
    assert "Third source text" not in out
    assert "[S7] (no source with this label was given)" in out
    assert grading.cited_sources(dict(answer, answer="I don't know.")) == "(the answer cites no [S#] source)"
    assert grading.cited_sources(dict(answer, condition="closed_book")).startswith("(closed book")


def test_freeze_removes_notes_and_sets_status():
    import datetime
    spec = importlib.util.spec_from_file_location("freeze_prereg", ROOT / "scripts" / "freeze_prereg.py")
    freeze_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(freeze_mod)
    draft = ("# Prereg\n\nStatus: DRAFT\n\nAuthor: N\nDate frozen: (fill in when you freeze)\n\n"
             "> **How to use this file.** Work through every note.\n> Second line of the note.\n\n"
             "## 2. Hypotheses\n\n- **H1.** RAG helps.\n\n"
             "> **Decide (2 minutes):** keep or edit.\n\n## 3. Design\n")
    out = freeze_mod.freeze(draft, datetime.date(2026, 11, 30))
    assert "Status: FROZEN" in out and "Date frozen: 2026-11-30" in out
    assert "Decide" not in out and "How to use" not in out and "Second line" not in out
    assert "- **H1.** RAG helps." in out and "## 3. Design" in out
    with pytest.raises(SystemExit):
        freeze_mod.freeze(out, datetime.date(2026, 12, 1))


def fill_sheet(path, flip_every=0):
    """Write made-up but rubric-consistent grades into a grading sheet."""
    df = pd.read_excel(path, sheet_name="grade", dtype=str).fillna("")
    labels = [("correct", "grounded"), ("incorrect", "ungrounded"), ("refusal", "na"),
              ("correct", "misgrounded"), ("correct", "ungrounded")]
    for i in df.index:
        j = int(df.at[i, "item_id"][1:])
        if flip_every and j % flip_every == 0:
            j += 1
        df.at[i, "correctness"], df.at[i, "groundedness"] = labels[j % len(labels)]
    df.loc[df.index[:1], "flag_ambiguous"] = "yes"
    with pd.ExcelWriter(path, engine="openpyxl") as xl:
        df.to_excel(xl, index=False, sheet_name="grade")


def run(step, cfg_path, *extra, expect_ok=True):
    proc = subprocess.run([sys.executable, str(SRC / step), "--config", str(cfg_path), *extra],
                          capture_output=True, text=True, cwd=ROOT)
    if expect_ok:
        assert proc.returncode == 0, f"{step} failed:\n{proc.stdout}\n{proc.stderr}"
    return proc


def test_end_to_end_with_mock_model(tmp_path):
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    cfg["llm"]["provider"] = cfg["judge"]["provider"] = "mock"
    cfg["analysis"]["bootstrap_reps"] = 300
    cfg["grading"]["second_grader_n"] = 8
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg))

    raw = tmp_path / "data" / "raw"
    raw.mkdir(parents=True)
    ops = synthetic_opinions()
    with open(raw / "opinions.jsonl", "w") as f:
        for op in ops:
            f.write(json.dumps(op) + "\n")
    (tmp_path / "data" / "benchmark").mkdir(parents=True)
    synthetic_questions(ops).to_csv(tmp_path / "data" / "benchmark" / "questions.csv", index=False)
    prereg = tmp_path / "PREREGISTRATION.md"
    prereg.write_text("# Prereg\n\nStatus: DRAFT\n")

    run("02_build_index.py", cfg_path)
    run("03_candidate_cases.py", cfg_path, "--n", "10")
    assert (tmp_path / "data" / "benchmark" / "candidate_cases.xlsx").exists()

    # Refuses to run before the preregistration is frozen; pilot mode is allowed.
    blocked = run("04_run_conditions.py", cfg_path, expect_ok=False)
    assert blocked.returncode != 0 and "not frozen" in (blocked.stdout + blocked.stderr)
    run("04_run_conditions.py", cfg_path, "--pilot", "2")
    assert len((tmp_path / "runs" / "pilot" / "answers.jsonl").read_text().splitlines()) == 4

    prereg.write_text("# Prereg\n\nStatus: FROZEN\n")
    run("04_run_conditions.py", cfg_path)
    answers = [json.loads(line) for line in open(tmp_path / "runs" / "answers.jsonl")]
    assert len(answers) == 24
    rag = [a for a in answers if a["condition"] == "rag"]
    assert all(len(a["retrieved"]) == cfg["index"]["top_k"] for a in rag)
    # Questions that name the case should find it with BM25.
    q = synthetic_questions(ops).set_index("question_id")
    named = [a for a in rag if q.loc[a["question_id"], "names_case"] == "yes"]
    assert all(a["gold_retrieved"] for a in named)

    # Rerunning is a no-op; changing a frozen input is refused.
    run("04_run_conditions.py", cfg_path)
    assert len((tmp_path / "runs" / "answers.jsonl").read_text().splitlines()) == 24
    prereg.write_text("# Prereg\n\nStatus: FROZEN\nedited after the fact\n")
    changed = run("04_run_conditions.py", cfg_path, expect_ok=False)
    assert "changed since answers were collected" in changed.stdout + changed.stderr
    prereg.write_text("# Prereg\n\nStatus: FROZEN\n")

    run("05_prepare_grading.py", cfg_path)
    grading = tmp_path / "grading"
    again = run("05_prepare_grading.py", cfg_path, expect_ok=False)
    assert "erase your grades" in again.stdout + again.stderr

    # Analysis refuses ungraded sheets, then runs once grades are in.
    ungraded = run("06_analyze.py", cfg_path, expect_ok=False)
    assert "not graded yet" in ungraded.stdout + ungraded.stderr
    assert not (grading / "sheet_regrade.xlsx").exists()  # regrade_fraction is 0
    main_sheet = pd.read_excel(grading / "sheet_main.xlsx", sheet_name="grade", dtype=str)
    assert "cited_sources" in main_sheet.columns
    key = pd.read_csv(grading / "key.csv").set_index("item_id")
    rag_rows = main_sheet[main_sheet["item_id"].map(key["condition"]) == "rag"]
    assert rag_rows["cited_sources"].str.startswith("[S1]").all()  # the mock cites [S1]
    fill_sheet(grading / "sheet_main.xlsx")
    run("06_analyze.py", cfg_path)  # second-grader sheet still blank: skipped, not an error
    fill_sheet(grading / "sheet_second_grader.xlsx", flip_every=3)
    run("06_analyze.py", cfg_path)

    summary = (tmp_path / "results" / "summary.md").read_text()
    for text in ("WARNING", "Primary analysis", "Correct answers with vs. without retrieval (H4)",
                 "By question type", "Retrieval", "second grader", "flagged"):
        assert text in summary, text
    assert "self, regraded later" not in summary
    assert (tmp_path / "results" / "hallucination_by_type.png").stat().st_size > 10_000

    run("07_auto_grader.py", cfg_path)
    auto = (tmp_path / "results" / "auto_grader.md").read_text()
    assert "LLM judge" in auto and "Logistic regression" in auto

    run("08_error_examples.py", cfg_path)
    examples = (tmp_path / "results" / "error_examples.md").read_text()
    assert "# Error analysis examples" in examples
    assert "The model went along with a false premise" in examples
    assert "Model answer:" in examples
