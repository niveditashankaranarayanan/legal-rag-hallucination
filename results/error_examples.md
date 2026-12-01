# Error analysis examples

Pulled from your grades to help write the error analysis. Counts are descriptive; the tests are in summary.md.

## RAG had the right opinion in its sources and still hallucinated (2)

### Q18 (rag), item G014

- Type: holding; names the case: no; grades: incorrect / misgrounded; gold opinion retrieved: True
- Question: In an August 2026 Second Department appeal, a worker injured when a boiler exploded in a public school moved to strike the City defendants' answer because they were late in identifying the boiler's manufacturer and installer. What did the court decide, and why?
- Gold answer: It affirmed denial of the motion, because his counsel submitted no good-faith affirmation as 22 NYCRR 202.7 requires and no good-faith effort was made, and in any event the delay was not shown to be willful and contumacious.
- Model answer: In *Shewbaran v. New York City Sch. Constr. Auth.*, the Appellate Division affirmed the Supreme Court's order denying the plaintiff's motion pursuant to CPLR 3126 to strike the answer of the City defendants [S1, S2]. The court reached this decision even though the City defendants failed to provide the requested name of the boiler's manufacturer and installer by the initial June 2022 deadline, as they ultimately provided the information on July 22, 2022, following a subsequent court directive [S1].
- Sources given: S1 Shewbaran v. New York City Sch. Constr. Auth., S2 Shewbaran v. New York City Sch. Constr. Auth., S3 People v. Williams, S4 Rivera v. City of New York, S5 Matter of McCollum
- Your note: Correct disposition and chronology but assigns affirmance to eventual disclosure rather than the real good faith affirmation/effort and willful and contumacious analysis

### Q19 (rag), item G029

- Type: holding; names the case: no; grades: correct / misgrounded; gold opinion retrieved: True
- Question: In a June 2026 Third Department disciplinary matter, a New York attorney had been disbarred in Louisiana after, while working as an appellate law clerk, she accessed confidential court documents and gave them to a litigant. What sanction did the Third Department impose, and why?
- Gold answer: It disbarred her based on her established misconduct in Louisiana, citing her knowing misuse of her law clerk position along with her failure to report her conviction and disbarment, her registration delinquency, and her failure to respond to the motion.
- Model answer: In the June 2026 disciplinary matter, the Third Department disbarred the respondent and struck her name from the roll of attorneys [S2, S3]. The court imposed this sanction given the totality of the circumstances, including her knowing misuse of her position as a law clerk with the intent to obtain a significant benefit or advantage for the litigant [S3].
- Sources given: S1 Matter of Chu, S2 Matter of Chu, S3 Matter of Chu, S4 People v. Trowell, S5 Matter of Lento

## RAG hallucinated when retrieval missed the opinion (0)

None.

## An answer cited a source for a claim that source doesn't support (2)

### Q18 (rag), item G014

- Type: holding; names the case: no; grades: incorrect / misgrounded; gold opinion retrieved: True
- Question: In an August 2026 Second Department appeal, a worker injured when a boiler exploded in a public school moved to strike the City defendants' answer because they were late in identifying the boiler's manufacturer and installer. What did the court decide, and why?
- Gold answer: It affirmed denial of the motion, because his counsel submitted no good-faith affirmation as 22 NYCRR 202.7 requires and no good-faith effort was made, and in any event the delay was not shown to be willful and contumacious.
- Model answer: In *Shewbaran v. New York City Sch. Constr. Auth.*, the Appellate Division affirmed the Supreme Court's order denying the plaintiff's motion pursuant to CPLR 3126 to strike the answer of the City defendants [S1, S2]. The court reached this decision even though the City defendants failed to provide the requested name of the boiler's manufacturer and installer by the initial June 2022 deadline, as they ultimately provided the information on July 22, 2022, following a subsequent court directive [S1].
- Sources given: S1 Shewbaran v. New York City Sch. Constr. Auth., S2 Shewbaran v. New York City Sch. Constr. Auth., S3 People v. Williams, S4 Rivera v. City of New York, S5 Matter of McCollum
- Your note: Correct disposition and chronology but assigns affirmance to eventual disclosure rather than the real good faith affirmation/effort and willful and contumacious analysis

### Q19 (rag), item G029

- Type: holding; names the case: no; grades: correct / misgrounded; gold opinion retrieved: True
- Question: In a June 2026 Third Department disciplinary matter, a New York attorney had been disbarred in Louisiana after, while working as an appellate law clerk, she accessed confidential court documents and gave them to a litigant. What sanction did the Third Department impose, and why?
- Gold answer: It disbarred her based on her established misconduct in Louisiana, citing her knowing misuse of her law clerk position along with her failure to report her conviction and disbarment, her registration delinquency, and her failure to respond to the motion.
- Model answer: In the June 2026 disciplinary matter, the Third Department disbarred the respondent and struck her name from the roll of attorneys [S2, S3]. The court imposed this sanction given the totality of the circumstances, including her knowing misuse of her position as a law clerk with the intent to obtain a significant benefit or advantage for the litigant [S3].
- Sources given: S1 Matter of Chu, S2 Matter of Chu, S3 Matter of Chu, S4 People v. Trowell, S5 Matter of Lento

## The model went along with a false premise (0)

None.

## Closed book answered confidently and was wrong (no refusal) (0)

None.

## The model said it didn't know (refusals) (31)

### Q01 (closed_book), item G035

- Type: factual; names the case: yes; grades: refusal / na
- Question: In Rosenberg v Tool Time Constr. Corp. (2d Dept 2026), how much in damages did Supreme Court award the plaintiffs after the inquest?
- Gold answer: After the inquest, Supreme Court awarded the plaintiffs $188,560 in damages against both defendants.
- Model answer: I don't know.

### Q02 (closed_book), item G054

- Type: factual; names the case: yes; grades: refusal / na
- Question: In Interasian Digital Tech. Holdings Ltd. v In Jin Moon Park (1st Dept 2026), what was the total amount of the Supreme Court judgment entered against the defendant?
- Gold answer: The judgment totaled $9,207,026.74: $3,690,995.04 plus $5,515,256.70 in pre-judgment interest and $775 in costs and disbursements.
- Model answer: I don't know.

### Q03 (closed_book), item G007

- Type: factual; names the case: yes; grades: refusal / na
- Question: In People v Ortega (1st Dept 2026), what offense was the defendant convicted of, and what sentence did he receive?
- Gold answer: He pleaded guilty to unlawful surveillance in the second degree and was sentenced to five years of probation.
- Model answer: I don't know.

### Q04 (closed_book), item G016

- Type: factual; names the case: yes; grades: refusal / na
- Question: In People v Goodman (3d Dept 2026), what reason did the People give for using a peremptory challenge on prospective juror No. 172?
- Gold answer: The People said they struck her because her son was incarcerated at the time.
- Model answer: I don't know.

27 more in results/item_level.csv.

## Items you flagged as ambiguous (2)

### Q18 (rag), item G014

- Type: holding; names the case: no; grades: incorrect / misgrounded; gold opinion retrieved: True
- Question: In an August 2026 Second Department appeal, a worker injured when a boiler exploded in a public school moved to strike the City defendants' answer because they were late in identifying the boiler's manufacturer and installer. What did the court decide, and why?
- Gold answer: It affirmed denial of the motion, because his counsel submitted no good-faith affirmation as 22 NYCRR 202.7 requires and no good-faith effort was made, and in any event the delay was not shown to be willful and contumacious.
- Model answer: In *Shewbaran v. New York City Sch. Constr. Auth.*, the Appellate Division affirmed the Supreme Court's order denying the plaintiff's motion pursuant to CPLR 3126 to strike the answer of the City defendants [S1, S2]. The court reached this decision even though the City defendants failed to provide the requested name of the boiler's manufacturer and installer by the initial June 2022 deadline, as they ultimately provided the information on July 22, 2022, following a subsequent court directive [S1].
- Sources given: S1 Shewbaran v. New York City Sch. Constr. Auth., S2 Shewbaran v. New York City Sch. Constr. Auth., S3 People v. Williams, S4 Rivera v. City of New York, S5 Matter of McCollum
- Your note: Correct disposition and chronology but assigns affirmance to eventual disclosure rather than the real good faith affirmation/effort and willful and contumacious analysis

### Q18 (closed_book), item G031

- Type: holding; names the case: no; grades: refusal / na
- Question: In an August 2026 Second Department appeal, a worker injured when a boiler exploded in a public school moved to strike the City defendants' answer because they were late in identifying the boiler's manufacturer and installer. What did the court decide, and why?
- Gold answer: It affirmed denial of the motion, because his counsel submitted no good-faith affirmation as 22 NYCRR 202.7 requires and no good-faith effort was made, and in any event the delay was not shown to be willful and contumacious.
- Model answer: I don't know.
- Your note: Explicit refusal with no material claims. The paragraph indicates a failure to attest to good faith attempts. Not clearly that no effoet happened. The provided passages donot clarify this discrepancy
