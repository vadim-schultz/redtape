import type { CompletenessFlags } from "../../../components/data-display/CompletenessChips";
import type { TranslationSummary } from "../../../services/candidateTranslationApi";
import type { CategoryTag } from "../../taxonomy/types";

export type { CategoryTag, TranslationSummary };

/** How a list was produced: no query, both retrieval legs, or full text alone (flag off or no vector). */
export const SEARCH_MODES = ["browse", "hybrid", "keyword"] as const;

export type SearchMode = (typeof SEARCH_MODES)[number];

/** One candidate of the ranked public list; `confidence` is the filter-aware card confidence. */
export type CandidateCard = {
  id: string;
  key: string;
  title: string;
  description: string | null;
  /** The language of title and description, such as "de" or "tr"; absent on older APIs. */
  text_locale?: string;
  description_source: string | null;
  categories: CategoryTag[];
  mention_count: number;
  confidence: number;
  /** The combined ranking score; older APIs omit it. */
  score?: number;
  /** Query match in 0..1, only on hybrid matches; null or absent otherwise. */
  similarity?: number | null;
  /** A stored translation exists for the request locale; null for German readers and absent on older APIs. */
  translation?: TranslationSummary | null;
  /** The display rating in 0..1 from the API; absent on older APIs, which the mapper covers with score. */
  rating?: number;
  /** The four completeness flags; absent on older APIs. */
  flags?: CompletenessFlags;
};

export type CandidateListResponse = {
  items: CandidateCard[];
  total: number;
  offset: number;
  limit: number;
  /** Absent on older APIs, which only browse. */
  search_mode?: SearchMode;
};

export * from "./detail";
