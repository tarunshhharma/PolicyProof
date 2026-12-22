# Grounded or not?

A small offline checker for short English support policies. It reports each claim separately so a correct opening sentence cannot hide an invented promise.

Run all five examples from this directory with Python 3.9+. The checker uses only the standard library and runs offline.

```sh
python checker.py
```

Try your own policy and answer, then run the tests.

```sh
python checker.py "Shipping is free. Keep your receipt." "Shipping is free, but delivery takes 2 days." --require "Keep your receipt."
python -m unittest -v
```

The first claim is supported by "Shipping is free." The delivery estimate is unsupported. "Keep your receipt." appears under `missing`. Repeat `--require` for each mandatory clause. Without it, the checker assumes no facts are mandatory.

You can also import the same checker from Python.

```python
from checker import check

result = check("Shipping is free.", "Shipping is free, but delivery takes 2 days.")
print([row["verdict"] for row in result["claims"]])  # ['supported', 'unsupported']
```

## How it decides

`check(reference, answer, required=())` splits both inputs at sentence boundaries, newlines, semicolons and some conjunctions. It indexes policy clauses after normalizing case, whitespace, final punctuation, a few contractions and working/business days. It preserves word order, numbers and conditions.

| Verdict | Evidence |
| --- | --- |
| supported | A whole normalized clause matches. |
| contradicted | Flipping one simple predicate such as "is" to "is not" produces a match. |
| ambiguous | The policy contains both versions. |
| unsupported | Neither version matches. This includes off-topic claims. |

Only supported claims count toward required facts. The checker returns original policy wording for review. A changed deadline gets flagged as unsupported because the checker cannot reason about numeric ranges.

## Where it fails

"Shipping costs nothing" misses "Shipping is free." I accepted that tradeoff because even a near-perfect word overlap can hide a changed fee or deadline. The checker keeps sentences with common condition words like "if" together to avoid dropping restrictions. It can still miss conditions like "For members, returns are free and shipping is free" and incorrectly support free shipping for everyone.

I would improve condition handling first. I would carry introductory restrictions such as "for members" into each clause, then test paired answers with and without the restriction.

Built with Codex using a fictional repair policy.
