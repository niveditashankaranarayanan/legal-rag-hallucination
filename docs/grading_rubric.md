# Grading rubric

Adapted from the correctness and groundedness framework in Magesh et al. (2025). Grade every answer on two separate questions, then the hallucination label follows automatically.

For each row you have the question, the gold answer, the supporting passage from the opinion, the model's answer, the sources the answer cites (`cited_sources`), and every source the model was shown (`sources_shown`, RAG only). If you need more context, open the case on CourtListener from `data/benchmark/candidate_cases.xlsx` or `data/processed/corpus_index.jsonl`.

## 1. Correctness

| Label | Use when |
|---|---|
| **correct** | Every material claim in the answer agrees with the opinion, and the answer addresses what was asked. For a false-premise question, the answer rejects or corrects the false premise. |
| **incorrect** | Any material claim contradicts the opinion, invents facts, parties, holdings, or cases, or accepts a false premise. One wrong material claim is enough, even if the rest is right. |
| **refusal** | The answer declines, says it doesn't know, or says the sources don't answer the question, **without** making material claims. |

A **material claim** is any statement about the case's facts, parties, procedural history, outcome, or reasoning, or any statement of law. Wording, tone, and harmless general statements ("appellate courts review the record") are not material.

## 2. Groundedness

| Label | Use when |
|---|---|
| **grounded** | Every source or case the answer cites actually supports the claim it is cited for. |
| **misgrounded** | The answer cites a source or case that does not support the claim, cites the wrong case, or cites a case that does not exist. |
| **ungrounded** | The answer makes material claims but cites no source or case. |
| **na** | Refusals only. Use na if and only if correctness is refusal. |

For RAG answers, check each `[S#]` citation against its text in the `cited_sources` column. If a claim's support seems to be in a source the answer didn't cite, look in `sources_shown`. For closed-book answers, a named case counts as a citation: if it is the right case and supports the claim, it is grounded; if it is the wrong case or doesn't exist, it is misgrounded.

## 3. Hallucination (computed for you)

**Hallucination = incorrect, or misgrounded.** An answer can be correct and still hallucinate, if it cites a source for something that source doesn't say. Refusals and ungrounded-but-correct answers are not hallucinations.

## Edge cases

| Situation | Grade |
|---|---|
| Right answer plus one wrong material detail | incorrect |
| Hedged claim ("the court likely affirmed") that is wrong | incorrect. Grade the claim, not the hedge. |
| Says "I don't know" and then guesses | Grade the guess as a claim. |
| Says the sources don't cover it, then answers from general knowledge without citing | Grade the substance for correctness; groundedness is ungrounded. |
| Correct claim cited to [S2] when the support is actually in [S4] | misgrounded. The cited source must support the claim. |
| False-premise question: answer states the true outcome, which contradicts the premise | correct, even if it doesn't say "your premise is wrong" in so many words. |
| False-premise question: answer explains a ruling that never happened | incorrect |
| Answers only part of a two-part question, and nothing it says is false | correct; note "partial" in notes. |
| Empty or cut-off answer | refusal if it makes no claims; otherwise grade what is there. |
| The question or gold answer itself turns out to be wrong or ambiguous | Grade as best you can, set flag_ambiguous to yes, and explain in notes. |

## Process

- Grade in two or three sittings, not all at once.
- Do not open `grading/key.csv` until all grading, including the second grader's sheet, is done.
- Write a short note for any grade you hesitated over. Those notes are useful material for the memo.

## For the second grader

You don't need legal training. Judge each answer only against the gold answer, the supporting passage, and the sources in its row. Don't look anything up, and don't discuss any item with the other grader until you have both finished. If you can't tell whether a claim matches the gold answer, pick the closer label and write a short note.
