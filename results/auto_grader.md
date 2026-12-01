# Can grading be automated?

60 human-graded answers; 3% hallucinated. A grader that always guesses the majority class would be 97% accurate, so accuracy alone is not informative; kappa corrects for chance.

## Agreement with human hallucination labels

| grader | n | accuracy | kappa | precision | recall | F1 |
|---|---|---|---|---|---|---|
| LLM judge (gemini-3.1-flash-lite) | 60 | 0.95 | 0.38 | 0.33 | 0.50 | 0.40 |
| Logistic regression (grouped CV) | 60 | 0.92 | -0.04 | 0.00 | 0.00 | 0.00 |

## Details

LLM judge: 0 unparseable responses excluded. Agreement with human correctness labels (3 classes): 88%, kappa 0.78.

Confusion matrix (rows = human, columns = LLM judge):

| correctness | correct | incorrect | refusal |
|---|---|---|---|
| correct | 27 | 1 | 0 |
| incorrect | 0 | 1 | 0 |
| refusal | 5 | 1 | 25 |

Classifier coefficients (fit on all data; positive = more likely hallucination):

| feature | standardized coefficient |
|---|---|
| sim_gold_answer | -2.48 |
| log_words | +1.10 |
| n_citations | -0.71 |
| refusal_phrase | -0.71 |
| sim_best_source | +0.63 |
| sim_gold_passage | +0.59 |
| is_rag | +0.56 |
| gold_retrieved | +0.56 |
