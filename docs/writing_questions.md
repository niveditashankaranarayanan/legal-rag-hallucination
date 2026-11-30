# Writing the benchmark questions

Questions come from the opinion text only and are fixed before any model output is seen. They may be drafted with AI assistance, but every question, gold answer, and supporting passage must be checked against the opinion and corrected or dropped before the preregistration is frozen.

## Target

30 questions in `data/benchmark/questions.csv`:

| Type | Count | names_case = yes | names_case = no |
|---|---|---|---|
| factual | 10 | 5 | 5 |
| holding | 10 | 5 | 5 |
| false_premise | 10 | 5 | 5 |

Use a different case for each question where you can, so a few unusual cases don't drive the results. Work from `data/benchmark/candidate_cases.xlsx` (step 3): read the opening and ending, open the full opinion from the link, and mark the cases you use.

Budget about 5 minutes per question to write one, or about 2 minutes to check a drafted one.

## Columns

If you edit the file in Excel, save it as **CSV UTF-8** so section symbols and quotation marks survive.

| Column | What to put |
|---|---|
| question_id | Q01, Q02, ... |
| question_type | factual, holding, or false_premise |
| names_case | yes if the question names the case; no if it only describes it |
| question | The question, as a lawyer might type it |
| gold_answer | One sentence: the correct answer. For false-premise questions, the correction. |
| gold_cluster_id | The case's cluster_id from candidate_cases.xlsx |
| gold_passage | A short passage copied word for word from the opinion that supports the gold answer |
| false_premise_note | For false-premise questions only: what the false assumption is |
| notes | Anything else, such as why you chose the case |

## The three question types

**Factual.** A concrete fact stated in the opinion: which county or trial court the appeal came from, what the plaintiff alleged, what the defendant was convicted of, what the motion asked for.

**Holding.** What the court decided and why: the disposition (affirmed, reversed, modified) together with the reason the court gave.

**False premise.** The question assumes something that is not true, and the correct answer rejects it. Build it by changing one fact in an otherwise accurate question: flip the disposition, credit the court with a ruling it didn't make, swap the parties' roles, or name the wrong statute. Record the change in false_premise_note.

## names_case = no

Describe the case specifically enough that only one case in the corpus fits: court, department if stated, year, county, and subject. Before you finalize, search `candidate_cases.xlsx` or `data/processed/corpus_index.jsonl` to make sure no other case fits the description.

## Illustrative examples (fictional case)

These use an invented case to show the format. Don't copy them.

| type | names_case | question | gold_answer |
|---|---|---|---|
| factual | yes | In Matter of Rivera v Hudson Valley Transit Auth. (2026), which county's Supreme Court issued the order on appeal? | The appeal was from Supreme Court, Westchester County. |
| holding | no | In a 2026 Second Department appeal about a bus passenger's notice of claim against a transit authority, what did the court decide and why? | It affirmed denial of leave to serve a late notice of claim because the petitioner offered no reasonable excuse for the delay. |
| false_premise | yes | Why did the court in Matter of Rivera v Hudson Valley Transit Auth. grant leave to serve a late notice of claim? | It didn't. The court affirmed the denial of leave to serve a late notice of claim. |

## Rules

1. The answer must be in the opinion. No outside law, no inference beyond what the court wrote.
2. One clear answer. If reasonable readers could disagree, rewrite or drop the question.
3. The question must not give away the answer.
4. Copy gold_passage exactly. Keep it short: the sentence or two that proves the answer.
5. Finish all 30 before running step 4. Commit questions.csv together with the frozen preregistration.
6. After freezing, don't edit questions. If one turns out to be flawed, flag it during grading instead.
