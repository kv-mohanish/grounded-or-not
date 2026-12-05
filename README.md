# Grounded or not

This deterministic Python checker compares an answer with a reference document. It reports a verdict, score, reason, and available evidence for each claim, plus an overall label. It uses only the Python standard library.

## Run it

```sh
python grounded.py examples/policy.txt examples/mixed.txt
```

Add `--json` for machine-readable output or `--missing` to list possibly missing policy facts.

## How verdicts are decided

1. Split the answer into sentences, and split on `and` when both sides have at least three content words.
2. Score each claim by the share of its normalized, stemmed content words found in the best-matching reference sentence. On a tie, prefer a sentence containing the claim's numbers.
3. Scores below `0.45` are `unsupported`. At `0.45` or above, a number outside the reference sentence's numeric values (when both sides have numbers), a negation mismatch, or a conflicting defective-item shipping charge gives `contradicted`.
4. For the remaining claims, dropping an `only for` restriction or adding `all`, `every`, or `always` without a match gives `partial`. Otherwise, scores of `0.75` or higher are `supported` and the rest are `partial`.
5. The overall label is the shared verdict, `mixed` when verdicts differ, or `unsupported` when there are no claims.

## Where it gets things wrong

- Paraphrases can score too low, and sentences that share many words can score too high even when they describe different rules.
- Number and negation checks work at sentence level. They can miss differences in units or attach a number or negation to the wrong part of a claim.
- Each claim uses one reference sentence, so evidence spread across multiple sentences can be missed. The `--missing` flag can also list facts irrelevant to the customer's question.

## One thing I'd change
The checker only matches the policy's exact words, so "Final sale items are non-returnable" is wrongly marked contradicted even though it's true. I'd add synonym and negation-prefix normalization first, then try an embedding or NLI model as a second 