import { VStack } from "@chakra-ui/react";
import { useState } from "react";

import { DocumentTranslationSection } from "../../../../components/data-display/DocumentTranslationSection";
import {
  SectionAccordion,
  type AccordionSectionSpec,
} from "../../../../components/data-display/SectionAccordion";
import {
  useLocale,
  type LocaleContextValue,
} from "../../../../contexts/LocaleContext";
import type { CandidateDetail, ScreenshotCapture } from "../../types";
import { FlowSection } from "../FlowDiagram";
import CandidateEvidence from "./CandidateEvidence";
import CandidateHeader from "./CandidateHeader";
import CandidateSources from "./CandidateSources";
import NeighbourSection from "./NeighbourSection";

export interface CandidateDetailContentProps {
  candidate: CandidateDetail;
  captures: ScreenshotCapture[];
}

type Translate = LocaleContextValue["t"];

const DEFAULT_OPEN = ["ingress", "egress", "flow"];

/** The German page is the source text, so its translation is not offered in German. */
const GERMAN = "de";

/** The sections every locale sees, in display order. */
function detailSections(
  candidate: CandidateDetail,
  captures: ScreenshotCapture[],
  t: Translate,
): AccordionSectionSpec[] {
  return [
    {
      value: "ingress",
      title: t("candidates.ingress"),
      content: (
        <NeighbourSection
          items={candidate.ingress}
          emptyText={t("candidates.ingress_empty")}
        />
      ),
    },
    {
      value: "egress",
      title: t("candidates.egress"),
      content: (
        <NeighbourSection
          items={candidate.egress}
          emptyText={t("candidates.egress_empty")}
        />
      ),
    },
    {
      value: "flow",
      title: t("candidates.flow"),
      content: <FlowSection candidate={candidate} />,
    },
    {
      value: "evidence",
      title: t("candidates.evidence"),
      content: <CandidateEvidence candidate={candidate} captures={captures} />,
    },
    {
      value: "sources",
      title: t("candidates.sources"),
      content: <CandidateSources sources={candidate.sources} />,
    },
  ];
}

/** The translated document section; it loads only while it is open. */
function documentSection(
  candidateId: string,
  openItems: string[],
  t: Translate,
): AccordionSectionSpec {
  return {
    value: "document",
    title: t("candidates.document_title"),
    content: (
      <DocumentTranslationSection
        candidateId={candidateId}
        enabled={openItems.includes("document")}
      />
    ),
  };
}

/** Compose the loaded candidate header and its accessible detail sections. */
export default function CandidateDetailContent({
  candidate,
  captures,
}: CandidateDetailContentProps) {
  const { t, locale } = useLocale();
  const [openItems, setOpenItems] = useState<string[]>(DEFAULT_OPEN);

  const sections = detailSections(candidate, captures, t);
  if (locale !== GERMAN) {
    sections.push(documentSection(candidate.id, openItems, t));
  }

  return (
    <VStack align="stretch" gap={8}>
      <CandidateHeader candidate={candidate} />
      <SectionAccordion
        sections={sections}
        defaultOpen={DEFAULT_OPEN}
        onOpenChange={setOpenItems}
      />
    </VStack>
  );
}
