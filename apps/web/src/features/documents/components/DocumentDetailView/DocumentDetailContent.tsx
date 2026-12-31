import { VStack } from "@chakra-ui/react";
import { useState } from "react";

import { SectionAccordion } from "../../../../components/data-display/SectionAccordion";

import { documentSections } from "./DocumentDetailSections";
import type {
  DocumentDetailViewModel,
  DocumentSectionKey,
} from "./documentDetailViewModel";
import AliasChips from "./AliasChips";
import DocumentSummaryCard from "./DocumentSummaryCard";
import OfficialSourceSection from "./OfficialSourceSection";
import RelatedDocumentsSection from "./RelatedDocumentsSection";

export interface DocumentDetailContentProps {
  viewModel: DocumentDetailViewModel;
}

const DEFAULT_OPEN: DocumentSectionKey[] = [
  "needs",
  "used_for",
  "prerequisites",
  "leads_to",
  "flow",
];

/** The summary card, the document's own sections in an accordion, then the official source. */
export default function DocumentDetailContent({
  viewModel,
}: DocumentDetailContentProps) {
  const [openItems, setOpenItems] = useState<string[]>(DEFAULT_OPEN);
  const { document, officialSourceTitle } = viewModel;

  return (
    <VStack align="stretch" gap={6}>
      <DocumentSummaryCard document={document} />
      <AliasChips title={document.title} aliases={document.aliases ?? []} />
      <SectionAccordion
        sections={documentSections(viewModel, openItems)}
        defaultOpen={DEFAULT_OPEN}
        onOpenChange={setOpenItems}
      />
      <RelatedDocumentsSection documentId={document.id} />
      {document.official_url ? (
        <OfficialSourceSection
          url={document.official_url}
          title={officialSourceTitle}
        />
      ) : null}
    </VStack>
  );
}
