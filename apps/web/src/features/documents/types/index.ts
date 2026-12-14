import type { CompletenessFlags } from "../../../components/data-display/CompletenessChips";
import type { ListQueryState } from "../../../services/listQuery";
import type { SearchMode, TranslationSummary } from "../../candidates/types";
import type { CategoryTag } from "../../taxonomy/types";

export type DocumentTag = CategoryTag;

/** One listed document (a discovered candidate); `tags` run most confident first. */
export type DocumentSummary = {
  id: string;
  title: string;
  description: string | null;
  tags: DocumentTag[];
  /** Kept while the contract test reads it; no card UI shows it. */
  confidence: number;
  /** The display rating in 0..1 that the badge shows. */
  rating: number;
  /** The four completeness steps; null when the API sent none. */
  flags: CompletenessFlags | null;
  /** Query match in 0..1; null when the list is not a hybrid search, so no ring shows. */
  similarity: number | null;
  /** Set when a stored translation exists for the reader's locale; the card then offers it in a pop-over. */
  translation: TranslationSummary | null;
  /** The item page the card links to; a summary without one links to its candidate page. */
  detailPath?: string;
  /** The language of the title, such as "de" or "pl"; absent when the response names none. */
  text_locale?: string;
};

export type DocumentListResponse = {
  items: DocumentSummary[];
  total: number;
  offset: number;
  limit: number;
  search_mode: SearchMode;
};

/** The sibling group a document belongs to, with its localized label. */
export type DocumentGroup = {
  code: string;
  label: string;
};

/** One document as `GET /api/v1/documents` sends it (the API's `DocumentCard`). */
export type DocumentCard = {
  id: string;
  slug: string;
  title: string;
  description: string | null;
  description_source?: string | null;
  categories: DocumentTag[];
  mention_count: number;
  /** The best member confidence times the resolution confidence, so it is discounted. */
  confidence: number;
  flags: CompletenessFlags;
  /** The display rating; the API derives it from the discounted confidence. */
  rating: number;
  translation?: TranslationSummary | null;
  group?: DocumentGroup | null;
  /** The language of title and description; absent on older APIs. */
  text_locale?: string;
};

export type DocumentCardListResponse = {
  items: DocumentCard[];
  total: number;
  offset: number;
  limit: number;
};

/** The group siblings of a document as `GET /api/v1/documents/:id/related` sends them. */
export type DocumentRelatedResponse = {
  items: DocumentCard[];
  group_total: number;
};

/** One other name of a document and the locale that the name is written in. */
export type DocumentAlias = {
  text: string;
  text_locale: string;
};

/** Search and page of the documents list (results are always best first, so there is no sort); the taxonomy chips travel beside it. */
export type DocumentListQuery = ListQueryState<never, never>;

/** Everything one page of the documents list depends on. */
export type DocumentListRequest = {
  categories: string[];
  query: DocumentListQuery;
};

/** A document as the dormant requirement list names it. */
export type RequiredDocument = {
  id: string;
  slug: string;
  title: string;
  description?: string | null;
};

export type JurisdictionPathNode = {
  code: string;
  name: string;
  kind: string;
  openplz_type?: string | null;
};

export type RequirementRead = {
  id: string;
  required_document: RequiredDocument;
  notes: string | null;
};

/** A document that another document needs first (ingress) or that needs this one (egress). */
export type DocumentNeighbour = {
  id: string;
  slug: string;
  title: string;
  procedure_title: string;
  excerpt: string;
  condition: string | null;
  is_optional: boolean;
  basis: "explicit" | "derived_single_issued";
};

/** A candidate that belongs to the document; `id` is the candidate id the card links to. */
export type DocumentMember = {
  id: string;
  key: string;
  title: string;
  description: string | null;
  categories: DocumentTag[];
  confidence: number;
  flags: CompletenessFlags;
  method: "alias" | "score" | "adjudicated" | "singleton";
  rating: number;
};

/** One source excerpt that backs the document's text. */
export type DocumentSource = {
  excerpt: string;
  is_optional: boolean;
  procedure_title: string;
  role: "required" | "form" | "issued";
  portal_url: string | null;
  condition: string | null;
  text_locale: string;
};

/** One screenshot of a source page, with the time it was fetched. */
export type DocumentScreenshot = {
  url: string;
  fetched_at: string;
};

export type DocumentDetail = {
  id: string;
  slug: string;
  title: string;
  description?: string | null;
  official_url: string | null;
  jurisdiction_id: string;
  jurisdiction_path: JurisdictionPathNode[];
  requirements: RequirementRead[];
  /** Other names of the document; the page shows those that differ from the title. Absent on older APIs. */
  aliases?: DocumentAlias[];
  categories?: CategoryTag[];
  ingress: DocumentNeighbour[];
  egress: DocumentNeighbour[];
  members: DocumentMember[];
  members_truncated: boolean;
  sources: DocumentSource[];
  screenshots: DocumentScreenshot[];
  representative_candidate_id: string | null;
  /** The language of the title and the description, such as "de" or "pl"; absent on older APIs. */
  text_locale?: string;
  /** The display rating in 0..1 that the header badge shows; absent on older APIs. */
  rating?: number;
  /** The four completeness flags that the badge's steps show; absent on older APIs. */
  flags?: CompletenessFlags;
};
