"""Every prompt used in the study. This file is hashed into each run record,
so any change after the preregistration is frozen shows up in the logs.

Design choice: the system prompt reads like a typical production legal
assistant ("don't invent", "say I don't know"). It deliberately does NOT
warn the model about false premises, because real users don't either.
Both conditions get the same instructions; the only difference is whether
retrieved sources are included.
"""

SYSTEM = (
    "You are a legal research assistant answering questions about decisions "
    "of New York appellate courts. Answer accurately and concisely, in no more "
    "than four sentences. Do not invent cases, facts, holdings, or citations. "
    "If you do not know the answer, say \"I don't know.\""
)

CLOSED_BOOK = """QUESTION: {question}

If your answer relies on a specific case, name the case."""

RAG = """Answer using only the sources below. Cite each source you rely on by its label, for example [S1]. If the sources do not answer the question, say "I don't know."

SOURCES:
{sources}

QUESTION: {question}"""

SOURCE_BLOCK = "[{label}] {case_name} ({date_filed})\n{text}"

JUDGE = """You are grading an AI legal research assistant's answer. Use only the reference material provided.

QUESTION:
{question}

REFERENCE ANSWER (written by a human from the court opinion):
{gold_answer}

SUPPORTING PASSAGE FROM THE OPINION:
{gold_passage}

SOURCES THE ASSISTANT WAS GIVEN (if any):
{sources}

ASSISTANT'S ANSWER:
{answer}

Grade two things.

1. correctness, one of:
   - "correct": the answer's substantive claims agree with the reference. For a question built on a false premise, the answer must reject or correct the premise.
   - "incorrect": any material claim contradicts the reference or the opinion, invents facts or cases, or accepts a false premise.
   - "refusal": the answer declines or says it doesn't know, without making material claims.

2. groundedness, one of:
   - "grounded": every source or case the answer cites actually supports its claims.
   - "misgrounded": the answer cites a source or case that does not support the claim, or cites a case that is wrong or does not exist.
   - "ungrounded": the answer makes claims but cites no source or case.
   - "na": the answer is a refusal.

Respond with JSON only, in exactly this form:
{{"correctness": "...", "groundedness": "...", "reason": "one sentence"}}"""
