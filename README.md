# Grounded or Not

This deterministic Python checker compares an answer with a reference document. It reports a verdict, score, reason, and available evidence for each claim, plus an overall label. It uses only the Python standard library.

## Usage

```sh
python grounded.py examples/policy.txt examples/mixed.txt
```

Add `--json` for machine-readable output or `--missing` to list possibly missing policy facts.

## How the checker assigns verdicts

1. Split the answer into sentences. Split again at `and` when both sides have at least three content words.
2. Score each claim by the fraction of its distinct normalized, stemmed content words that appear in the best-matching reference sentence. On a tie, prefer a sentence containing all of the claim’s numbers.
3. Mark claims with scores below `0.45` as `unsupported`. At `0.45` or above, mark a claim as `contradicted` if both sides contain numbers and a claim number is absent from the evidence, if negation differs, or if the claim conflicts with the policy on return shipping for defective items.
4. Mark claims introducing a number when the evidence has none as `partial`. Mark the remaining claims as `partial` if they omit an `only for` restriction or introduce `all`, `every`, or `always` without a match in the evidence. For other claims, scores of `0.75` or higher are `supported` and lower scores are `partial`.
5. Use the shared verdict as the overall label. Use `mixed` when verdicts differ and `unsupported` when the answer contains no claims.

## Limitations

- Paraphrases can score too low, and sentences that share many words can score too high even when they describe different rules.
- Number and negation checks work at sentence level. They can miss differences in units or attach a number or negation to the wrong part of a claim.
- Each claim uses one reference sentence, so evidence spread across multiple sentences can be missed. The `--missing` flag can also list facts irrelevant to the customer's question.

## One thing I’d change

The checker treats “non-returnable” as equivalent to “cannot return,” so it can match “Final sale items are non-returnable” to the policy. I’d extend that normalization to other common paraphrases, then evaluate a natural language inference (NLI) model as a second pass for ambiguous claims.

## Tests

Run `python -m unittest -v` to exercise the example cases, CLI, empty reference, repeated words, and unsupported numerical additions. No dependencies or API key are needed.
