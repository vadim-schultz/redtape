import { DocumentTranslationSection } from "../../../../components/data-display/DocumentTranslationSection";
import type { AccordionSectionSpec } from "../../../../components/data-display/SectionAccordion";
import type { LocaleContextValue } from "../../../../contexts/LocaleContext";
import type { DocumentDetail } from "../../types";

import DocumentEvidence from "./DocumentEvidence";
import DocumentFlowSummary from "./DocumentFlowSummary";
import DocumentMemberCards from "./DocumentMemberCards";
import DocumentNeighbourCards from "./DocumentNeighbourCards";

type Translate = LocaleContextValue["t"];
type SectionSpec = AccordionSectionSpec | null;

/** The accordion value of the contents section, which loads only while it is open. */
export const CONTENTS_ITEM = "contents";

function prerequisitesSection(
  document: DocumentDetail,
  t: Translate,
): SectionSpec {
  if (document.ingress.length === 0) return null;
  return {
    value: "prerequisites",
    title: t("documents.prerequisites"),
    content: <DocumentNeighbourCards items={document.ingress} />,
  };
}

function leadsToSection(document: DocumentDetail, t: Translate): SectionSpec {
  if (document.egress.length === 0) return null;
  return {
    value: "leads_to",
    title: t("documents.leads_to"),
    content: <DocumentNeighbourCards items={document.egress} />,
  };
}

function flowSection(document: DocumentDetail, t: Translate): SectionSpec {
  if (document.ingress.length === 0 && document.egress.length === 0) {
    return null;
  }
  return {
    value: "flow",
    title: t("candidates.flow"),
    content: (
      <DocumentFlowSummary
        ingress={document.ingress.length}
        egress={document.egress.length}
      />
    ),
  };
}

function evidenceSection(document: DocumentDetail, t: Translate): SectionSpec {
  if (document.sources.length === 0 && document.screenshots.length === 0) {
    return null;
  }
  return {
    value: "evidence",
    title: t("candidates.evidence"),
    content: (
      <DocumentEvidence
        sources={document.sources}
        screenshots={document.screenshots}
      />
    ),
  };
}

function contentsSection(
  document: DocumentDetail,
  t: Translate,
  openItems: string[],
): SectionSpec {
  const candidateId = document.representative_candidate_id;
  if (!candidateId) return null;
  return {
    value: CONTENTS_ITEM,
    title: t("documents.contents"),
    content: (
      <DocumentTranslationSection
        candidateId={candidateId}
        enabled={openItems.includes(CONTENTS_ITEM)}
      />
    ),
  };
}

function membersSection(document: DocumentDetail, t: Translate): SectionSpec {
  if (document.members.length === 0) return null;
  return {
    value: "members",
    title: t("documents.made_up_of", { count: document.members.length }),
    content: <DocumentMemberCards members={document.members} />,
  };
}

/** The document's accordion sections in page order; a section with no data is left out. */
export function documentSections(
  document: DocumentDetail,
  t: Translate,
  openItems: string[],
): AccordionSectionSpec[] {
  return [
    prerequisitesSection(document, t),
    leadsToSection(document, t),
    flowSection(document, t),
    evidenceSection(document, t),
    contentsSection(document, t, openItems),
    membersSection(document, t),
  ].filter((section): section is AccordionSectionSpec => section !== null);
}
