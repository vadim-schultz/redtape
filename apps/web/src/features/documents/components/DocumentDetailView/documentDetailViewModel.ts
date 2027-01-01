import type { LocaleContextValue } from "../../../../contexts/LocaleContext";
import type { DocumentDetail } from "../../types";

type Translate = LocaleContextValue["t"];

/** The document page's sections, in display order. */
export const DOCUMENT_SECTION_KEYS = [
  "needs",
  "used_for",
  "services",
  "prerequisites",
  "leads_to",
  "flow",
  "evidence",
  "contents",
  "members",
] as const;

export type DocumentSectionKey = (typeof DOCUMENT_SECTION_KEYS)[number];

export interface DocumentSectionModel {
  key: DocumentSectionKey;
  title: string;
}

/** Everything the document page renders, built from the detail and the reader's labels. */
export interface DocumentDetailViewModel {
  document: DocumentDetail;
  officialSourceTitle: string;
  sections: DocumentSectionModel[];
}

interface SectionRule {
  hasData: (document: DocumentDetail) => boolean;
  title: (document: DocumentDetail, t: Translate) => string;
}

type ItemListKey = "needs" | "used_for" | "services";

/** A section that shows the entries of one list of the item page, under the label `labelKey`. */
function itemListRule(
  list: ItemListKey,
  labelKey: "documents.needs" | "documents.used_for" | "documents.services",
): SectionRule {
  return {
    hasData: (document) => (document.item?.[list].length ?? 0) > 0,
    title: (_, t) => t(labelKey),
  };
}

/** Which sections show, and their titles; a section with no data is left out. */
const SECTION_RULES: Record<DocumentSectionKey, SectionRule> = {
  needs: itemListRule("needs", "documents.needs"),
  used_for: itemListRule("used_for", "documents.used_for"),
  services: itemListRule("services", "documents.services"),
  prerequisites: {
    hasData: (document) => document.ingress.length > 0,
    title: (_, t) => t("documents.prerequisites"),
  },
  leads_to: {
    hasData: (document) => document.egress.length > 0,
    title: (_, t) => t("documents.leads_to"),
  },
  flow: {
    hasData: (document) =>
      document.ingress.length > 0 || document.egress.length > 0,
    title: (_, t) => t("candidates.flow"),
  },
  evidence: {
    hasData: (document) =>
      document.sources.length > 0 || document.screenshots.length > 0,
    title: (_, t) => t("candidates.evidence"),
  },
  contents: {
    hasData: (document) => Boolean(document.representative_candidate_id),
    title: (_, t) => t("documents.contents"),
  },
  members: {
    hasData: (document) => document.members.length > 0,
    title: (document, t) =>
      t("documents.made_up_of", { count: document.members.length }),
  },
};

function sectionsFor(
  document: DocumentDetail,
  t: Translate,
): DocumentSectionModel[] {
  return DOCUMENT_SECTION_KEYS.filter((key) =>
    SECTION_RULES[key].hasData(document),
  ).map((key) => ({ key, title: SECTION_RULES[key].title(document, t) }));
}

/** The page's view model, or undefined while the detail is not loaded. */
export function buildDocumentDetailViewModel(
  document: DocumentDetail | undefined,
  t: Translate,
): DocumentDetailViewModel | undefined {
  if (!document) return undefined;
  return {
    document,
    officialSourceTitle: t("documents.official_source"),
    sections: sectionsFor(document, t),
  };
}
