# Does Retrieval Stop Legal Hallucinations?

**A preregistered pilot evaluation on New York appellate opinions**
Nivedita Shankaranarayanan

## Summary

Legal AI vendors have claimed that retrieval-augmented generation (RAG) prevents hallucinations. Stanford RegLab's preregistered evaluation of commercial legal research tools found that retrieval reduces hallucinations but does not eliminate them (Magesh et al., 2025). This project runs a small, preregistered version of that test on a setup I fully control:

- **Corpus:** 240 recent decisions of the New York Appellate Division, a two-stage random sample (10 evenly spaced random weeks between May and October 2026, then a random sample of every case filed in those weeks) collected through CourtListener.
- **Benchmark:** 30 questions drawn from those opinions (10 factual, 10 about holdings, 10 built on a false premise), each with a gold answer and a supporting passage copied from the opinion.
- **Experiment:** one language model answers every question twice, once from memory (closed book) and once with retrieved passages (RAG). Same model, same instructions, same question. The only difference is the sources.
- **Measurement:** I grade every answer by hand with a fixed rubric, and a second grader independently scores a random half to measure how reliably the rubric can be applied.
- **Automation:** I test whether an LLM judge or a simple, interpretable classifier can reproduce the human grades, since human grading is what limits evaluations like this.

## Background

This project grew out of feasibility research I did for a legal edition of an on-premises RAG product at my current employer. That work raised a question I couldn't answer from vendor claims alone: how much does retrieval actually reduce hallucinations on legal questions, and where does it still fail? This repository is an independent pilot built entirely on public court opinions and open tools. No employer code, data, client information, or results are used.

## Research questions

1. **RQ1 (primary).** Does retrieval reduce the hallucination rate compared with closed-book answers to the same questions?
2. **RQ2.** How do false-premise questions change hallucination rates in each condition?
3. **RQ3.** When RAG answers hallucinate, is it because retrieval missed the right opinion, or because the model misused sources it was given?
4. **RQ4.** Can an LLM judge or a feature-based classifier reproduce human hallucination grades?

Hypotheses, outcome definitions, and the full analysis plan are in [`PREREGISTRATION.md`](PREREGISTRATION.md), which was frozen and committed before any answers were collected.

## Design

**Corpus.** A seeded random sample of Appellate Division opinions filed between May and October 2026, after the evaluated model's training cutoff (March 2026, per its model card). The sample covers nine weeks (the tenth chosen window, October 30 to 31, was a two-day remainder with no cases): Second Department 130 opinions, First 60, Third 43, Fourth 7. This matters for interpretation: in the closed-book condition the model cannot know these cases, so a correct closed-book response is usually an honest "I don't know," and a hallucination is a fabrication rather than a misremembered fact.

**Benchmark.** Questions are written from the opinion text only, before any model output is seen. Half name the case; half describe it (court, year, county, subject), which makes retrieval harder and more realistic. See [`docs/writing_questions.md`](docs/writing_questions.md).

**Retrieval.** Opinions are split into 250-word chunks with 50-word overlap, each tagged with the case name and date. BM25 retrieves the top 5 chunks. BM25 is a deliberate baseline: it is transparent and handles exact case names well. Dense retrieval is available as a robustness check.

**Outcomes.** Following the correctness and groundedness framework in Magesh et al. (2025), each answer is graded:

- **Correctness:** correct, incorrect, or refusal.
- **Groundedness:** grounded, misgrounded, ungrounded, or na (refusals).
- **Hallucination** = incorrect, or misgrounded (citing a source for a claim it doesn't support).

The rubric is in [`docs/grading_rubric.md`](docs/grading_rubric.md).

**Analysis.** The primary comparison is paired: each question is answered in both conditions, so I use an exact McNemar test and a bootstrap confidence interval that resamples questions, not answers. Secondary analyses break results down by question type and by whether retrieval found the right opinion. Reliability is reported as Cohen's kappa.

## Repository layout

```
PREREGISTRATION.md         hypotheses and analysis plan, frozen before data collection
config.yaml                every setting in one place (court, dates, model, retrieval, seeds)
.env.example               template for your two API keys (copy to .env)
scripts/setup.sh           one-command setup for macOS/Linux
scripts/setup.ps1          one-command setup for Windows
src/
  00_check_setup.py        pre-flight: packages, keys, CourtListener, Gemini
  01_collect_opinions.py   sample and download opinions from CourtListener
  02_build_index.py        chunk opinions for retrieval
  03_candidate_cases.py    export cases to read while writing questions
  04_run_conditions.py     ask every question closed-book and with RAG
  05_prepare_grading.py    blinded grading spreadsheets with dropdown labels
  06_analyze.py            primary, secondary, reliability, and sensitivity analyses
  07_auto_grader.py        LLM judge and classifier vs. human grades
  08_error_examples.py     real examples of each failure pattern, for the error analysis
  prompts.py               every prompt used, in one file
  courtlistener.py         CourtListener API client
  retrieval.py             chunking, BM25, and dense retrieval
  llm.py                   Gemini wrapper (plus a mock model used only by the tests)
  grades.py, common.py     shared helpers and label checks
scripts/                   setup, and freeze_prereg.py to freeze the preregistration
tests/                     offline tests with fake APIs, and an end-to-end run on synthetic data
docs/                      rubric, question-writing guide, memo outline
data/benchmark/questions.csv   the benchmark
runs/                      every prompt and raw model response, with input hashes
grading/                   grading sheets and the item key
results/                   summary.md, figures, item- and question-level CSVs
```

## Setup

You need Python 3.10 or newer and two free API keys:

| Key | Where to get it |
|---|---|
| `COURTLISTENER_TOKEN` | Create an account at courtlistener.com, then open your profile and the API tab |
| `GEMINI_API_KEY` | aistudio.google.com, then Get API key. Use a personal Google account and leave the project on the Free tier: never click Set up billing. |

Then, from the project folder:

| | macOS / Linux (Terminal) | Windows (PowerShell) |
|---|---|---|
| 1. Install | `bash scripts/setup.sh` | `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1` |
| 2. Add keys | Open the new `.env` file, paste both keys after the `=` signs, save | Same |
| 3. Check | Run the same command again | Same |

The second run installs nothing new; it runs the offline tests and then `src/00_check_setup.py`, which confirms your keys work, the court ID exists, the date-window search returns cases from inside the window, opinion text downloads, and the Gemini model answers a one-line test call. Fix anything marked FAIL before going on. The keys live only in `.env`, which is in `.gitignore`.

Before running the steps below, activate the environment in each new terminal window, so `python` means the project's Python:

- macOS / Linux: `source .venv/bin/activate`
- Windows PowerShell: `Set-ExecutionPolicy -Scope Process Bypass` then `.\.venv\Scripts\Activate.ps1`

## Running the study

| Step | Command | What happens | Time |
|---|---|---|---|
| 0 | `python src/00_check_setup.py` | Pre-flight checks. Rerun any time something looks wrong. | 1 min |
| 1 | `python src/01_collect_opinions.py --max-wait 90000` | Lists every case in 10 random weeks, then downloads a random sample of 240 opinions. Paces itself under CourtListener's limits, saves after every page and opinion, survives network drops, and resumes if stopped. `--max-wait 0` rebuilds the corpus file from what's downloaded. | about 400 requests: 1 to 3 hours with a membership |
| 2 | `python src/02_build_index.py` | Chunks opinions for retrieval. | 1 min |
| 3 | `python src/03_candidate_cases.py` | Exports the corpus cases to `data/benchmark/candidate_cases.xlsx`. Write the questions in `data/benchmark/questions.csv`. | 4 to 6 hours of writing |
| 4a | `python src/04_run_conditions.py --pilot 3` | Optional dry run on 3 questions, saved to `runs/pilot/` and never analyzed. | 2 min |
| 4b | `python scripts/freeze_prereg.py`, then commit | Removes the editing notes, sets `Status: FROZEN` and the date, and prints the file's hash. Locks the plan before data collection. | 1 min |
| 4c | `python src/04_run_conditions.py` | 60 answers (30 questions x 2 conditions). Refuses to run unless frozen. | about 10 min |
| 5 | `python src/05_prepare_grading.py` | Writes blinded grading sheets. Grade `sheet_main.xlsx`; send `sheet_second_grader.xlsx` and the rubric to the second grader. A `cited_sources` column shows only the sources each answer cites. | 3 to 4 hours of grading, plus 1 to 2 for the second grader |
| 6 | `python src/06_analyze.py` | Writes `results/summary.md` and the figure. | seconds |
| 7 | `python src/07_auto_grader.py` | Writes `results/auto_grader.md`. | 15 to 30 min |
| 8 | `python src/08_error_examples.py` | Writes `results/error_examples.md`: real answers grouped by failure pattern, to choose examples for the memo. | seconds |

## Reproducibility

- All randomness (sampling, shuffling, bootstrap) uses seeds from `config.yaml`.
- `runs/run_meta.json` stores SHA-256 hashes of the preregistration, questions, prompts, and config. Step 4 refuses to mix answers produced from different versions of those files.
- Every prompt and raw response is saved in `runs/answers.jsonl`, so the analysis can be rerun without calling the model again.
- The model is run at Google's recommended default temperature, so a fresh run will not reproduce the exact answers. The logged answers are the data of record.
- Tests: `pytest -q` runs offline. Fake versions of CourtListener and Gemini check step 1's sampling, filtering, and resume behavior, rate-limit retries, and the pre-flight checks. Unit tests cover HTML cleanup, chunking, the McNemar test, and the hallucination definition. An end-to-end test runs steps 2 to 7 on synthetic cases with a mock model and made-up grades.

## Limitations

- **Small pilot.** 30 questions supports estimates with wide intervals, not definitive conclusions.
- **Small corpus.** With 240 opinions, retrieval has far fewer distractors than a real legal database, which likely makes RAG look better than it would at scale.
- **One court, one model, one retriever.** Results may differ for other jurisdictions, models, and for commercial tools with better retrieval.
- **Partial blinding.** Condition labels are hidden during grading, but RAG answers cite `[S1]`-style sources, so the condition is often guessable.
- **Same person checked and graded the questions.** The second grader measures reliability but does not remove this.
- **Second grader.** The second grader is a family member and not a lawyer. The rubric is meant to be applied from the gold answer, supporting passage, and sources alone, but a non-lawyer may miss legal nuance, and a family relationship could inflate agreement if items were discussed. Items are not discussed until both sets of grades are final.
- **Post-cutoff design.** Closed-book answers test whether the model admits ignorance, not what it remembers.
- **Text similarity features are crude.** The classifier is a baseline, not a production grader.

## Data and ethics

- Court opinions are public records, obtained through the CourtListener API from the Free Law Project.
- No employer code, data, client information, or internal results are used.
- The second grader is a volunteer (a family member) who grades AI-generated answers to public legal questions. No personal data is collected.
- The study runs entirely on the Gemini API free tier, with no billing account linked. The free tier may use inputs to improve Google's products; only public court text and my own questions are sent.

## AI assistance

Code in this repository was written with AI assistance (Claude, by Anthropic). Benchmark questions were drafted with AI assistance from the opinion text; I checked every question, gold answer, and supporting passage against the opinion. The research question, design decisions in the preregistration, all human grading, and the interpretation of results are my own. I reviewed and ran all of the code myself.

## References

- Dahl, M., Magesh, V., Suzgun, M., & Ho, D. E. (2024). Large legal fictions: Profiling legal hallucinations in large language models. *Journal of Legal Analysis*, 16(1).
- Magesh, V., Surani, F., Dahl, M., Suzgun, M., Manning, C. D., & Ho, D. E. (2025). Hallucination-free? Assessing the reliability of leading AI legal research tools. *Journal of Empirical Legal Studies*, 22, 216-242. https://doi.org/10.1111/jels.12413
- Free Law Project. CourtListener REST API, v4. https://www.courtlistener.com/help/api/rest/
