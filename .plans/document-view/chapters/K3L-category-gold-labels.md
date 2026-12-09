---
name: Chapter K3L - Category gold labels and review
overview: "The chief of staff draws and labels the category sample, the owner reviews the labels, and the baseline precision and recall of the current extractor are recorded."
id: K3L
depends_on: ["K3"]
touches: [".plans/document-view/probes/"]
execution: chief-of-staff
isProject: false
---

# K3L - Category gold labels and review

**Depends on:** K3 · **Architecture:** [00-architecture.md](../00-architecture.md) · **Rollout:** [01-rollout.md](../01-rollout.md)

## Goal

After K3L, a reviewed gold set of about 150 captured pages exists, with a category label for each page. The current extractor's precision and recall per code are recorded against this set. K4 uses the set for its calibration and threshold. The owner reviews the labels, as for the gold pairs of document-resolution (O-1 there). If the owner does not answer, the chief's labels are used and reported as "unverified" (O-3).

## Read first

- [00-architecture.md](../00-architecture.md): D-10, and the extraction gold gate in I5.
- [01-rollout.md](../01-rollout.md): D-12 and the probe environment rules.
- K3's sample builder: its fixed seed gives the same sample on a rerun.

## Coordination scope

**Add:**

- `.plans/document-view/probes/category-gold-v1.json`: the labelled sample. Page identifiers, codes and a label source only. No page text and no secret.
- `.plans/document-view/probes/category-gold-review.md`: the owner's review notes.

**Do not edit:** the repository code, the database, or any chapter.

## Work items

1. Run K3's sample builder against production in one command. Source `~/.config/redtape/probe.env` inside that command only. Never print its values. Write the sample to the probes folder.
2. Label each page. Record the label source and the labeller for each row. Do not use the extractor's own output as the label. That would make the gold set circular.
3. Pages the chief cannot label are excluded and counted in the review notes. They are not guessed.
4. Hand the file to the owner for review. Record the owner's decision or the default in O-3.
5. Measure the current extractor against the labelled set. Record precision, recall and the none rate per code in the ledger.

No TDD loop applies. This chapter writes labels, not code (C-13).

## Tests or document checks

| Check | Happy path | Negative path |
| --- | --- | --- |
| Labels | Each sampled page has one label and one label source. | A page with no label is excluded and counted, and no label is inferred from extractor output. |

## Review gate

- The sample has the size K3 set, and the seed is recorded.
- The owner's review is recorded, or the "unverified" default is recorded.
- The ledger holds the baseline precision and recall per code.

## Out of scope

- Changes to extraction: K4 and K5.
- Production writes of any kind.

## Verification

```bash
# Run from the repository root. The probe environment is sourced inside the one command only.
set -a; . ~/.config/redtape/probe.env; set +a; <K3 sample builder command with the seed recorded>
```

Expected: the probes folder holds the sample and the review notes. The ledger holds the baseline numbers.

## Refactor report

No code. No refactor pass applies.

## Git workflow

- Record the sample and the notes on the docs or loop branch, as the chief of staff decides. Do not create a chapter branch.
- Commit the labelled file with `docs(plans): add document view category gold labels`. The chief commits; no implementer does.
- Do not push except when the release chapter pushes the loop branch.
