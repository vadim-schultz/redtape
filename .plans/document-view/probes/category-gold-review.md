# Category gold set: review notes

Written for: the project owner, who reviews the labels (O-3).

- **Sample:** a census of the 192 captured pages that carry a mention (owner decision D-15, 2026-12-14). No draw and no seed.
- **Labeller:** the chief of staff. Each label comes from the cleaned text of the page: its title and its first 1,500 characters. The stored extractor codes were not read while labelling, so the set is not circular.
- **Excluded pages:** 0. Every page was readable.
- **Labels:** 57 pages have no category (an empty list, a valid "no category" label). The other 135 pages carry 1 to 5 codes, using 18 distinct codes.
- **Convention:** each page gets the most specific code the page supports. A parent code is used only where no leaf fits, for example `mobility-and-vehicles` for a road-transport subsidy.
- **Repeats:** several pages are the same portal or form captured more than once (the Deutsche Rentenversicherung online services, the BOP portal, the accident-insurance notices, the Berufliche Rehabilitation page). Each copy has the same label.

## Measurement against the stored extractor output

The predictions are the stored mention codes of each page, which is the production output. No model was run.

| Scope | Correct | Predicted | Gold | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Leaf level (this convention) | 41 | 257 | 135 | 0.16 | 0.30 |
| Parent level (leaves collapsed to their parent) | 82 | 211 | 135 | 0.39 | 0.61 |

Exact set agreement: 35 of 192 pages. 58 pages have no stored code.

The per-code table is in the ledger. Most of the leaf-level gap is a convention difference: the extractor often answers with a parent code (`taxes-and-finance`, `social-benefits`, `retirement-and-old-age`) where the label names a leaf.

## Questions for the owner

1. Keep the leaf-first convention, or score at parent level? The parent-level numbers are above.
2. Accept the repeated pages with identical labels, or label each copy on its own?
3. Review the labels. If there is no answer, the chief's labels are used and reported as "unverified" (O-3).
