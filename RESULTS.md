# Results

400 synthetic documents, seed 7. Run with `python scripts/evaluate.py`.

## Offline setups (no API key)

| Setup | Precision | Recall | False flags | Missed | Editor hours saved* |
|---|---|---|---|---|---|
| rules_only | 1.000 | 0.722 | 0 | 116 | 43.4 |
| rules_heuristic | 0.416 | 0.883 | 519 | 49 | 40.3 |

Claim check only:

| Setup | Caught | False flags | Missed |
|---|---|---|---|
| rules_only | 0 of 116 | 0 | 116 |
| rules_heuristic | 67 of 116 | 519 | 49 |

What this shows: the rules catch every style, taxonomy and structure issue with no
false flags. The heuristic claim check catches more claims, but it adds 519 false
flags, so it ends up saving less editor time than rules alone. A smarter judgment
step is only worth it if it can cut those false flags.

## LLM setups

Fill these in after running with `ANTHROPIC_API_KEY` set. Do not put numbers on a
resume until they come from a real run.

| Setup | Precision | Recall | False flags | Missed | Editor hours saved* |
|---|---|---|---|---|---|
| hybrid_llm | | | | | |
| llm_all | | | | | |

Model used:  
Date run:  

\* From `config/time_model.json`: 12 min manual review per doc, 3 min skim per doc
with the tool, 1 min per flag reviewed, 6 min per missed issue.
