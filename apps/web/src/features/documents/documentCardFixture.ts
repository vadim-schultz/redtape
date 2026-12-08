import type { DocumentCard } from "./types";

/** A document card as `GET /api/v1/documents` sends it, with overrides for one test. */
export function documentCardFixture(
  overrides: Partial<DocumentCard> = {},
): DocumentCard {
  return {
    id: "d-1",
    slug: "passport",
    title: "Passport",
    description: "Proof of identity.",
    description_source: null,
    categories: [],
    mention_count: 2,
    confidence: 0.8,
    flags: {
      has_category: true,
      has_edges: false,
      has_snapshot: true,
      has_screenshot: false,
    },
    rating: 0.8,
    translation: null,
    group: null,
    ...overrides,
  };
}
