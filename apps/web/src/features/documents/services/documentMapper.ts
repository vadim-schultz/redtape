import type {
  CandidateCard,
  CandidateListResponse,
  SearchMode,
} from "../../candidates/types";
import type {
  DocumentAlias,
  DocumentCard,
  DocumentCardListResponse,
  DocumentListResponse,
  DocumentSummary,
  DocumentTag,
} from "../types";

/** The other names of a document as the page reads them; a response that omits them gives none. */
export function toDocumentAliases(
  aliases: readonly DocumentAlias[] | undefined,
): DocumentAlias[] {
  return (aliases ?? []).map(({ text, text_locale }) => ({
    text,
    text_locale,
  }));
}

/** Canonical category tags in the API's confidence order. */
function sortedTags(categories: DocumentTag[]): DocumentTag[] {
  return [...categories].sort((a, b) => b.confidence - a.confidence);
}

/** The rating a card shows; an older API sends none, so the score or else the confidence stands in. */
function ratingIn(card: CandidateCard): number {
  return card.rating ?? card.score ?? card.confidence;
}

/** The similarity a card shows: only hybrid matches have one, whatever else the payload carries. */
function similarityIn(card: CandidateCard, mode: SearchMode): number | null {
  return mode === "hybrid" ? (card.similarity ?? null) : null;
}

/** A candidate card as the documents list shows it. */
export function toDocumentSummary(
  card: CandidateCard,
  mode: SearchMode = "browse",
): DocumentSummary {
  return {
    id: card.id,
    title: card.title,
    description: card.description,
    tags: sortedTags(card.categories),
    confidence: card.confidence,
    rating: ratingIn(card),
    flags: card.flags ?? null,
    similarity: similarityIn(card, mode),
    translation: card.translation ?? null,
    detailPath: `/candidates/${card.id}`,
    text_locale: card.text_locale,
  };
}

/** A page of candidates as a page of documents. */
export function toDocumentListResponse(
  page: CandidateListResponse,
): DocumentListResponse {
  const mode = page.search_mode ?? "browse";

  return {
    ...page,
    search_mode: mode,
    items: page.items.map((card) => toDocumentSummary(card, mode)),
  };
}

/**
 * A document card as the list shows it; its rating already reflects the discounted confidence.
 * A resolved card's id is a document id, which the candidate translation route cannot serve,
 * so the summary carries no translation until an API field carries the candidate id (D14).
 */
function toCardSummary(card: DocumentCard): DocumentSummary {
  return {
    id: card.id,
    title: card.title,
    description: card.description,
    tags: sortedTags(card.categories),
    confidence: card.confidence,
    rating: card.rating,
    flags: card.flags,
    similarity: null,
    translation: null,
    detailPath: `/documents/${card.id}`,
    text_locale: card.text_locale,
  };
}

/** A page of resolved document cards as a page of documents; the API sends no search mode, so it is browse. */
export function toDocumentCardListResponse(
  page: DocumentCardListResponse,
): DocumentListResponse {
  return {
    items: page.items.map(toCardSummary),
    total: page.total,
    offset: page.offset,
    limit: page.limit,
    search_mode: "browse",
  };
}
