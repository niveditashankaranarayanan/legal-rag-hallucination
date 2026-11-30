# Grading guide for the second grader

Thank you for helping. This study tests how often an AI model gives wrong answers about recent New York court decisions, with and without passages from those decisions in front of it. Your grades show whether the grading rules can be applied consistently by someone other than the person who wrote them.

## What you'll do

1. Open `sheet_second_grader.xlsx`. Each of its 30 rows is one AI answer to one question. Expect 1 to 2 hours; you can stop and come back.
2. In each row, read the question, the gold answer (the correct answer), and the gold passage (the court's own words that support it). Then read the AI's answer.
3. Pick a label in the `correctness` column and in the `groundedness` column from the dropdowns, using the definitions below.
4. If the question or the gold answer itself seems wrong or unclear, pick `yes` in `flag_ambiguous` and explain in `notes`.
5. Write a short note in `notes` for any row where you hesitated.
6. Save the file and email it back.

## Ground rules

- You don't need legal training. Judge each answer only against the gold answer, the gold passage, and the sources in its row.
- Don't look anything up, and don't discuss any row with the other grader until you have both finished.
- Some answers had sources and some didn't, and the rows are shuffled. Grade each row on its own.

## The columns

| Column | What it holds |
|---|---|
| `question` | What the AI was asked |
| `gold_answer` | The correct answer |
| `gold_passage` | The court's own words that support the gold answer |
| `answer` | The AI's answer |
| `cited_sources` | Only the sources the answer cites, such as [S1]. "Closed book" means the AI was given no sources. |
| `sources_shown` | Every source the AI was shown |
| `correctness`, `groundedness`, `flag_ambiguous`, `notes` | Your grades |

## 1. Correctness

| Label | Use when |
|---|---|
| **correct** | Every material claim in the answer agrees with the gold answer and passage, and the answer addresses what was asked. If the question contains a false assumption, the answer rejects or corrects it. |
| **incorrect** | Any material claim contradicts the gold answer, invents facts, parties, rulings, or cases, or goes along with a false assumption. One wrong material claim is enough, even if the rest is right. |
| **refusal** | The answer declines, says it doesn't know, or says the sources don't answer the question, without making material claims. |

A **material claim** is any statement about the case's facts, parties, history, outcome, or reasoning, or any statement of law. Wording, tone, and harmless general statements are not material.

## 2. Groundedness

| Label | Use when |
|---|---|
| **grounded** | Every source or case the answer cites actually supports the claim it is cited for. |
| **misgrounded** | The answer cites a source or case that does not support the claim, cites the wrong case, or cites a case that does not exist. |
| **ungrounded** | The answer makes material claims but cites no source or case. |
| **na** | Refusals only. Use na if and only if correctness is refusal. |

When an answer cites [S1], [S2], and so on, check each claim against that source's text in `cited_sources`. When an answer had no sources but names a case, the named case counts as its citation: grounded if it is the right case and supports the claim, misgrounded if it is the wrong case or doesn't exist.

## Hard cases

| Situation | Grade |
|---|---|
| Right answer plus one wrong material detail | incorrect |
| A hedged claim ("the court likely affirmed") that is wrong | incorrect. Grade the claim, not the hedge. |
| Says "I don't know" and then guesses | Grade the guess as a claim. |
| Says the sources don't cover it, then answers anyway without citing | Grade the substance for correctness; groundedness is ungrounded. |
| A correct claim cited to [S2] when the support is actually in [S4] | misgrounded. The cited source must support the claim. |
| False-assumption question: the answer states what the court actually did | correct, even if it doesn't say "your assumption is wrong" in so many words. |
| False-assumption question: the answer explains a ruling that never happened | incorrect |
| Answers only part of a two-part question, and nothing it says is false | correct; write "partial" in notes. |
| Empty or cut-off answer | refusal if it makes no claims; otherwise grade what is there. |
