import { VStack } from "@chakra-ui/react";
import { useState } from "react";

import { SectionAccordion } from "../../../../components/data-display/SectionAccordion";
import { useLocale } from "../../../../contexts/LocaleContext";
import type { DocumentDetail } from "../../types";

import { documentSections } from "./DocumentDetailSections";
import DocumentSummaryCard from "./DocumentSummaryCard";
import OfficialSourceSection from "./OfficialSourceSection";

export interface DocumentDetailContentProps {
  document: DocumentDetail;
  officialSourceTitle: string;
}

const DEFAULT_OPEN = ["prerequisites", "leads_to", "flow"];

/** The summary card, the document's own sections in an accordion, then the official source. */
export default function DocumentDetailContent({
  document,
  officialSourceTitle,
}: DocumentDetailContentProps) {
  const { t } = useLocale();
  const [openItems, setOpenItems] = useState<string[]>(DEFAULT_OPEN);
  const sections = documentSections(document, t, openItems);

  return (
    <VStack align="stretch" gap={6}>
      <DocumentSummaryCard document={document} />
      <SectionAccordion
        sections={sections}
        defaultOpen={DEFAULT_OPEN}
        onOpenChange={setOpenItems}
      />
      {document.official_url ? (
        <OfficialSourceSection
          url={document.official_url}
          title={officialSourceTitle}
        />
      ) : null}
    </VStack>
  );
}
