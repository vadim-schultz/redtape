# Linking probe, 2026-12-28

Question: which model links one "required documents" entry to the documents that services issue?

- `items.json`: 120 entries, drawn by mention weight from sample crawls of DE, BY, NW, BE and SN, each with the 10
  nearest documents by `bge-m3` similarity.
- `docs.json`: 601 document names derived by `gpt-oss-120b` from 1,234 of 1,256 issuance service keys. They stand in
  for the official names.
- `gold.json` and `gold.py`: the answer key. Claude wrote it before any model run. No person has checked it.
- `results/`: one result file for each model. `first-*.json` holds the first run of two models, before the empty replies
  were retried with a larger output limit.
- `run.py`, `retry.py` and `score.py` run and score. The crawl files are not committed.
- `pair.py` pairs the finder and the confirmer results. A link is kept when both models name it, and an invalid reply
  links nothing. `score.py` scores one model, so `pair.py` prints the pair's figures: `entries`, `wrong links`,
  `found links` and `invalid rows`. On the committed results it prints 120 entries, 0 wrong links, 21 of 25 found
  links and 0 invalid rows.

Limits: 25 links in 120 entries, so each figure has a wide margin. The two-model combination was chosen after the
results were known.
