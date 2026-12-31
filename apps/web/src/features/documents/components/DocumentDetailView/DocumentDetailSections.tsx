import type { ReactNode } from "react";

import { DocumentTranslationSection } from "../../../../components/data-display/DocumentTranslationSection";
import type { AccordionSectionSpec } from "../../../../components/data-display/SectionAccordion";
import type { DocumentDetail } from "../../types";

import type {
  DocumentDetailViewModel,
  DocumentSectionKey,
} from "./documentDetailViewModel";
import DocumentEvidence from "./DocumentEvidence";
import DocumentFlowSummary from "./DocumentFlowSummary";
import DocumentMemberCards from "./DocumentMemberCards";
import DocumentNeighbourCards from "./DocumentNeighbourCards";
import ItemLineCards from "./ItemLineCards";
import ItemServiceList from "./ItemServiceList";
import ItemUsedForSection from "./ItemUsedForSection";

type BodyRenderer = (document: DocumentDetail, enabled: boolean) => ReactNode;

/** The body of each section, keyed by section; the view model decides which sections appear. */
const SECTION_BODIES: Record<DocumentSectionKey, BodyRenderer> = {
  needs: (document) => <ItemLineCards lines={document.item?.needs ?? []} />,
  used_for: (document) =>
    document.item ? (
      <ItemUsedForSection documentId={document.id} page={document.item} />
    ) : null,
  services: (document) => (
    <ItemServiceList services={document.item?.services ?? []} />
  ),
  prerequisites: (document) => (
    <DocumentNeighbourCards items={document.ingress} />
  ),
  leads_to: (document) => <DocumentNeighbourCards items={document.egress} />,
  flow: (document) => (
    <DocumentFlowSummary
      ingress={document.ingress.length}
      egress={document.egress.length}
    />
  ),
  evidence: (document) => (
    <DocumentEvidence
      sources={document.sources}
      screenshots={document.screenshots}
    />
  ),
  contents: (document, enabled) =>
    document.representative_candidate_id ? (
      <DocumentTranslationSection
        candidateId={document.representative_candidate_id}
        enabled={enabled}
      />
    ) : null,
  members: (document) => <DocumentMemberCards members={document.members} />,
};

/** The accordion items of the view model's sections, in order; the contents body loads only while open. */
export function documentSections(
  viewModel: DocumentDetailViewModel,
  openItems: string[],
): AccordionSectionSpec[] {
  return viewModel.sections.map((section) => ({
    value: section.key,
    title: section.title,
    content: SECTION_BODIES[section.key](
      viewModel.document,
      openItems.includes(section.key),
    ),
  }));
}
