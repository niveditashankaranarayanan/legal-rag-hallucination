# Memo outline (writing sample)

Target: 4 to 6 pages, about 1,800 to 2,500 words, plus one figure and one or two tables. Write it yourself after step 7. This is the piece that shows your judgment, so the interpretation and wording should be yours.

## Title
A plain statement of the question, e.g. "Does Retrieval Stop Legal Hallucinations? A Preregistered Pilot on New York Appellate Opinions."

## 1. Question and why it matters (1 to 2 paragraphs)
- What vendors claim about RAG and hallucinations.
- What RegLab's studies found (Dahl et al. 2024; Magesh et al. 2025), in a sentence or two.
- What this pilot adds: a controlled comparison on a corpus you control, with false-premise questions and a test of automated grading.
- Your angle: you came to this from feasibility work on a legal RAG product. Describe it in general terms only.

## 2. Design (3 to 4 paragraphs)
- Corpus and why post-cutoff opinions (what that does to the closed-book condition).
- Benchmark: three question types, named vs. described cases, how you wrote gold answers.
- The two conditions, and that the only difference is the sources.
- Preregistration, partially blinded grading, independent second grader.

## 3. Results (the core)
- Primary result first: the two rates, the difference with its CI, the McNemar test. One sentence on what it means.
- Figure: hallucination by question type and condition.
- Retrieval: how often the right opinion was retrieved, and what happened when it wasn't.
- Reliability: your kappa with yourself and with the second grader. If agreement was weak, say so and say what it implies.
- One or two short, real examples of failures (quote the model's answer, not the opinion at length). Pick ones that teach something, such as a misgrounded citation or an accepted false premise.

## 4. Can grading be automated? (1 to 2 paragraphs)
- How the LLM judge and the classifier compared with your grades, using kappa rather than accuracy.
- Where they disagreed with you and why that matters for evaluating legal AI at scale.

## 5. Limitations (1 to 2 paragraphs, honest)
Small sample, one court, one model, one retriever, partial blinding, you wrote and graded the questions, text-similarity features are crude. Say which limitations could change the main conclusion and which probably don't.

## 6. What I would do next (1 paragraph)
How you would scale this into a real study: more courts and models, commercial tools, multiple trained graders, a stronger causal design, or turning the automated grader into a validated measurement tool. This is where the PhD direction shows.

## Writing tips
- Lead each section with the finding, then the evidence.
- Report every rate with its confidence interval and n.
- Say "consistent with," not "proves." A pilot this size shows direction and rough size, not certainty.
- Report results that went against your hypotheses as clearly as the ones that didn't.
- End with the AI assistance statement and references.

## References to start from (verify each before citing)
- Dahl, M., Magesh, V., Suzgun, M., & Ho, D. E. (2024). Large legal fictions: Profiling legal hallucinations in large language models. *Journal of Legal Analysis*, 16(1).
- Magesh, V., Surani, F., Dahl, M., Suzgun, M., Manning, C. D., & Ho, D. E. (2025). Hallucination-free? Assessing the reliability of leading AI legal research tools. *Journal of Empirical Legal Studies*, 22, 216-242.
- Lewis, P., et al. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. *Advances in Neural Information Processing Systems*, 33.
- Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement*, 20(1), 37-46.
