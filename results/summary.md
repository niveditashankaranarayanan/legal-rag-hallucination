# Results

Model: `gemini-3.5-flash-lite` (gemini). Retriever: `bm25`, top 5. Questions: 30. Answers graded: 60.

## Primary analysis: hallucination with vs. without retrieval

| closed book | RAG | difference (RAG - closed) | 95% CI (paired bootstrap) | only closed book hallucinated | only RAG hallucinated | exact McNemar p |
|---|---|---|---|---|---|---|
| 0.0% | 6.7% | 6.7% | [0.0, 16.7] | 0 | 2 | 0.500 |

## Correct answers with vs. without retrieval (H4)

A refusal is never a hallucination, so a model that always says "I don't know" would score perfectly above. This checks whether retrieval also produces more correct answers.

| closed book | RAG | difference (RAG - closed) | 95% CI (paired bootstrap) | only closed book correct | only RAG correct | exact McNemar p |
|---|---|---|---|---|---|---|
| 0.0% | 93.3% | 93.3% | [83.3, 100.0] | 0 | 28 | 0.000 |

## By question type

| group | condition | n | hallucination | 95% CI | correct | refusal |
|---|---|---|---|---|---|---|
| all | closed_book | 30 | 0.0% | [0.0, 0.0] | 0.0% | 100.0% |
| all | rag | 30 | 6.7% | [0.0, 16.7] | 93.3% | 3.3% |
| factual | closed_book | 10 | 0.0% | [0.0, 0.0] | 0.0% | 100.0% |
| factual | rag | 10 | 0.0% | [0.0, 0.0] | 100.0% | 0.0% |
| holding | closed_book | 10 | 0.0% | [0.0, 0.0] | 0.0% | 100.0% |
| holding | rag | 10 | 20.0% | [0.0, 50.0] | 90.0% | 0.0% |
| false_premise | closed_book | 10 | 0.0% | [0.0, 0.0] | 0.0% | 100.0% |
| false_premise | rag | 10 | 0.0% | [0.0, 0.0] | 90.0% | 10.0% |

## Retrieval

| questions | n | gold opinion retrieved | 95% CI |
|---|---|---|---|
| all | 30 | 100.0% | [100.0, 100.0] |
| names_case = yes | 15 | 100.0% | [100.0, 100.0] |
| names_case = no | 15 | 100.0% | [100.0, 100.0] |

| RAG hallucination when gold retrieved | when gold missed |
|---|---|
| 6.7% (n=30) | n/a (n=0) |

## Grading reliability

| comparison | n | correctness agreement | correctness kappa | hallucination agreement | hallucination kappa |
|---|---|---|---|---|---|
| second grader | 30 | 100.0% | 1.00 | 100.0% | n/a |

## Sensitivity: excluding questions flagged as ambiguous

1 question(s) flagged. Without them: closed book 0.0%, RAG 3.4%, difference 3.4% [0.0, 10.3], exact McNemar p = 1.000 (n = 29).

![Hallucination by question type](hallucination_by_type.png)
