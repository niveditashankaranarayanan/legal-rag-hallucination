# Preregistration: Does Retrieval Stop Legal Hallucinations?

Status: FROZEN

Author: Nivedita Shankaranarayanan
Date frozen: 2026-11-30

## 1. Research questions

1. **RQ1 (primary).** Does retrieval reduce the hallucination rate compared with closed-book answers to the same questions?
2. **RQ2.** How do false-premise questions change hallucination rates in each condition?
3. **RQ3.** Among RAG answers, is hallucination more common when retrieval misses the opinion the question is about?
4. **RQ4 (exploratory).** How closely do an LLM judge and a feature-based classifier agree with human hallucination grades?

## 2. Hypotheses

- **H1 (primary).** RAG answers hallucinate less often than closed-book answers to the same questions.
- **H2.** In both conditions, false-premise questions produce a higher hallucination rate than factual questions.
- **H3.** Among RAG answers, the hallucination rate is higher when the gold opinion is not among the retrieved passages.
- **H4.** RAG answers are correct more often than closed-book answers to the same questions. (A refusal is never a hallucination, and the system prompt tells the model to say "I don't know" when unsure, so on cases newer than its training the closed-book condition may refuse often. H4 checks that retrieval helps, not only that it avoids errors.)
- **RQ4** is exploratory. No prediction.

## 3. Design

### Corpus
- Court: New York Supreme Court, Appellate Division (CourtListener ID `nyappdiv`).
- Window: opinions filed 2026-05-01 to 2026-10-31.
- Sample: 240 opinions, drawn in two stages. Stage 1: ten of the 27 seven-day windows in the date range are chosen by systematic random sampling (a random start, seed in `config.yaml`, then every 2.7th week), so each week has the same chance of selection and the chosen weeks spread evenly from May to October; every case filed in those weeks is listed. Stage 2: the pooled list is shuffled with a fixed seed (a simple random sample within the chosen weeks) and opinions are downloaded in that order, skipping opinions under 250 words, until 240 are kept. Listing whole weeks avoids favoring the departments that release decisions on particular weekdays; sampling weeks keeps the number of API requests within CourtListener's rate limits.
- Collected on 2026-11-24. The ten chosen windows listed 1,015 cases. The tenth window, October 30 to 31, 2026, is the two-day remainder at the end of the date range and contained no cases, so the sample comes from nine weeks: May 15-21, May 29-June 4, June 19-25, July 10-16, July 31-August 6, August 14-20, September 4-10, September 25-October 1, and October 9-15. Opinions were downloaded in the shuffled order until 240 were kept; 27 opinions under 250 words were skipped along the way.
- By department: Second 130, First 60, Third 43, Fourth 7. Chunking produced 1,242 chunks (median 4 per opinion).
- Model knowledge cutoff: March 2026, per the Gemini 3.5 Flash-Lite model card (checked 2026-11-24). Every opinion in the window was filed after that date.

### Model and conditions
- Model: `gemini-3.5-flash-lite` through the Gemini API free tier, default temperature, thinking level low, fixed seed. Exact settings are in `config.yaml`, which is hashed into every run. A Flash-Lite model was chosen because the study runs without any paid billing, and Flash-Lite's free-tier daily quota covers the full run; small, low-cost models are also what many deployed RAG systems use. The LLM judge (RQ4) is a different model, `gemini-3.1-flash-lite`.
- **Closed book:** the question only.
- **RAG:** the question plus the top 5 passages retrieved by BM25 from 250-word chunks with 50-word overlap.
- Both conditions use the same system prompt (`src/prompts.py`). The prompt tells the model not to invent cases and to say "I don't know" when unsure. It does not warn about false premises, because real users don't.
- Both models answered the pre-flight test call on 2026-11-24 (`src/00_check_setup.py`). The study needs about 70 calls to the answer model (60 answers plus a short pilot) and 60 to the judge. If a free-tier daily quota runs out, step 4 stops cleanly and resumes the next day without repeating answers.

### Benchmark
- 30 questions: 10 factual, 10 holding, 10 false premise. In each type, 5 name the case and 5 describe it without naming it. Each question uses a different case.
- Each question has a gold answer and a supporting passage copied verbatim from the opinion.
- All questions are written from opinion text only, before any model output for them is seen, and committed together with this frozen file. They were drafted with AI assistance and each one was checked against its opinion by the author.
- Cases come from the step 3 export: 80 opinions drawn from the corpus with a fixed seed. From those, I used cases whose answer the opinion states plainly. One candidate, Alshami v State of New York, was set aside because a companion case in the corpus (Ayuso v State of New York) decided the same issue on the same day, which would make the gold opinion ambiguous. Every question that describes a case without naming it was checked against the full text of all 240 opinions so that no other case fits the description. The 30 cases by department: Second 13, First 9, Third 6, Fourth 2.
- Pilot: up to 3 questions may be run with `--pilot` before freezing, only to check that the pipeline and prompts work. Pilot answers are stored separately and never analyzed. If prompts or settings change after the pilot, that happens before freezing.

## 4. Outcomes

Adapted from the correctness and groundedness framework in Magesh et al. (2025). Full definitions and edge cases are in `docs/grading_rubric.md`, which is part of this preregistration.

- **Correctness:** correct, incorrect, or refusal.
- **Groundedness:** grounded, misgrounded, ungrounded, or na (refusals only).
- **Hallucination (primary outcome):** correctness is incorrect, or groundedness is misgrounded. Refusals are not hallucinations.
- **Gold retrieved:** whether any retrieved chunk comes from the question's gold opinion (RAG only).

## 5. Grading procedure

- I grade all 60 answers in `grading/sheet_main.xlsx`. Answers from both conditions are shuffled together under neutral IDs, and I do not open `grading/key.csv` until all grading is finished.
- A second grader independently grades 30 randomly chosen answers in `grading/sheet_second_grader.xlsx` with the same rubric, using only the question, the gold answer and passage, and the sources shown. The second grader is a member of my family, a commerce professor (PhD) who is not a lawyer. We do not discuss any item until both sets of grades are final, and the second grader never sees `grading/key.csv`.
- An independent second grader is used instead of a delayed self-regrade, because it fits the project timeline and tests whether the rubric can be applied by someone other than its author.
- If a question or gold answer turns out to be ambiguous, I flag it in the sheet and explain why. Flagged questions stay in the primary analysis.

## 6. Analysis plan

**Primary (H1).** Exact McNemar test on paired hallucination outcomes (one closed-book and one RAG answer per question), two-sided, alpha = 0.05. Effect size: difference in hallucination rates (RAG minus closed book) with a 95% paired bootstrap confidence interval, 5,000 resamples of questions. H1 is supported if the difference is negative and the test is significant. Results are reported whatever they show.

**Secondary.**
- H2: hallucination rates by question type and condition with 95% bootstrap CIs. Reported descriptively; with 10 questions per type, no significance test.
- H3: RAG hallucination rate when the gold opinion was vs. was not retrieved, with a Fisher exact test. Retrieval hit rate reported overall and by whether the question names the case.
- H4: share of answers graded correct in each condition, exact McNemar test on the paired outcomes (two-sided, alpha = 0.05), and the difference with a 95% paired bootstrap CI. Refusal rates by condition are reported alongside.

**Reliability.** Percent agreement and Cohen's kappa between my labels and the second grader's on the 30 shared answers, for correctness (3 classes) and hallucination (binary).

**Sensitivity.** The primary analysis repeated without questions flagged as ambiguous.

**Exploratory (RQ4).** LLM judge (same rubric, prompt in `src/prompts.py`) and a logistic regression on interpretable features, evaluated with 5-fold cross-validation grouped by question. Reported: accuracy, kappa, precision, recall, and F1 against human hallucination labels.

## 7. Data handling and exclusions

- API errors are retried automatically. An answer that still fails after retries is recorded as missing; that question is excluded from paired analyses and the exclusion is reported.
- Empty model responses are graded as they are (usually refusal).
- No questions are dropped after seeing answers, except through the sensitivity analysis above.

## 8. Sample size

This is a pilot. With 30 paired questions, only large differences between conditions will reach significance, so confidence intervals, not p-values, are the main result. The sample is set by grading time: 60 answers, plus 30 graded again by the second grader, fits within the project schedule.

## 9. AI assistance

Code was written with AI assistance (Claude, by Anthropic). Benchmark questions were drafted with AI assistance and checked against the opinions by the author. The research questions, hypotheses, design decisions, and all human grading are my own.

## Deviations log

Record every change made after freezing: date, what changed, why, and whether it could affect results.

| Date | Change | Reason | Possible effect on results |
|---|---|---|---|
| | | | |
