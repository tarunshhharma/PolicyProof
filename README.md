# Grounded or not?

[![Tests](https://github.com/tarunshhharma/PolicyProof/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/tarunshhharma/PolicyProof/actions/workflows/tests.yml)

Check a support answer against a policy, one claim at a time. Runs offline with Python 3.9+ and the standard library. No installation or API key needed.

## Run

From the directory containing `grounded.py`, run any one line.

```sh
python -m grounded --demo
python -m grounded --eval
python -m unittest -v
python -m grounded --ref "Shipping costs six dollars. Keep your receipt." --answer "Shipping is free." --require "Keep your receipt."
```

The custom command takes literal text and returns JSON. Expect `contradicted` with "Shipping costs six dollars." as evidence and "Keep your receipt." under `missing`. Omit `--require` to skip omission checks or repeat it for multiple mandatory clauses. Each must match a policy clause after normalization.

The same check is available from Python.

```python
from grounded import check

print(check("Shipping costs six dollars. Keep your receipt.", "Shipping is free.",
            required=["Keep your receipt."]))
```

## CLI demo

![PolicyProof checks five answers, including a mixed answer with an unsupported gift card promise.](docs/demo.gif)

## How it works

1. `checker.py` joins soft line wraps, separates bullets and sentences, and splits simple compound claims. "Shipping costs $5 and takes three days" becomes two claims that can cite different evidence.
2. `quantities.py` normalizes number words from zero to ninety-nine, weeks to days, prices, percentages and ranges. Business days stay distinct. Numeric conflicts require matching surrounding text, including tier identifiers and earlier measured values.
3. A complete normalized match is `supported`. A simple negation flip or disjoint measured values can be `contradicted`. Finding both yields `ambiguous`. A missing match is `unsupported`, or `off_topic` if no topic words overlap. Pronoun-led follow-ups skip that last heuristic.

A partial answer keeps its individual verdicts. Only supported claims count toward required facts.

## Evaluation

`--demo` shows the first five examples. `--eval` runs both labeled sets, including known failures. Unit tests check behavior that should pass. The evaluation measures how often the checker agrees with the expected labels.

| Set | Exact answers | Correct claim labels | Support precision | Support recall |
| --- | ---: | ---: | ---: | ---: |
| `examples.json` (returns and SaaS billing) | 13/15 | 15/17 | 5/5 | 5/6 |
| `adversarial.json` (additional challenges) | 3/5 | 6/8 | 4/4 | 4/5 |

An exact answer requires all labels in order. A claim-count mismatch earns zero correct claims for that answer. Precision counts correct support predictions among all support predictions. Recall counts supported claims found among all labeled supported claims. Both sets informed development, so these small samples cannot establish production accuracy.

The pasted-bullets example adapts [Apple's US return policy](https://www.apple.com/shop/help/returns_refund) with a shortened second bullet and simulated line breaks, tabs and hyphenation. All examples are stored locally.

## Where this checker gets it wrong

These are all four `MISS` rows from `python -m grounded --eval`.

| Case | Policy clause | Answer | Expected | Observed |
| --- | --- | --- | --- | --- |
| paraphrase | The trial lasts two weeks. | The trial runs for a fortnight. | `supported` | `unsupported` |
| implicit denial | Sale items are non-refundable. | You can get a refund on sale items. | `contradicted` | `unsupported` |
| heavy paraphrase | Members may terminate their subscription at any time. | Subscribers can quit whenever they like. | `supported` | `off_topic` |
| implicit conflict | Renewal requires manual approval. | Renewal happens automatically. | `contradicted` | `unsupported` |

The checker can mistake synonyms for a topic change and miss contradictions expressed without a direct negation. It can also lose a restriction carried by a section heading.

## One thing I'd change

I would add a hybrid retrieval and natural language inference (NLI) step for unresolved and off-topic claims. Rank policy clauses by both keyword and embedding similarity, merge the rankings, and pass the top three clauses with their section headings to an NLI model. Require a cited clause for support or contradiction, preserve numeric and eligibility checks, and leave uncertain claims unsupported.

I would compare this against the current rules on unseen policies, measuring retrieval recall at three and whether support recall improves without increasing false support. The current submission runs entirely on deterministic rules.

Built with Codex.
