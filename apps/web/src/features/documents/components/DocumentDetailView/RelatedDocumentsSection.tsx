import { VStack } from "@chakra-ui/react";

import EntityCard from "../../../../components/data-display/EntityCard";
import { SectionAccordion } from "../../../../components/data-display/SectionAccordion";
import { useLocale } from "../../../../contexts/LocaleContext";
import { useDocumentRelatedQuery } from "../../hooks/useDocumentRelatedQuery";
import type { DocumentCard } from "../../types";

const RELATED_SECTION = "related";

export interface RelatedDocumentsSectionProps {
  /** The document whose group siblings are listed. */
  documentId: string;
}

interface RelatedCardsProps {
  items: DocumentCard[];
}

/** One card per sibling, each linked to its own page. */
function RelatedCards({ items }: RelatedCardsProps) {
  return (
    <VStack align="stretch" gap={3}>
      {items.map((item) => (
        <EntityCard
          key={item.id}
          title={item.title}
          description={item.description}
          link={{ href: `/documents/${item.id}`, label: item.title }}
        />
      ))}
    </VStack>
  );
}

/** The siblings of a document as cards in one accordion section; renders nothing when there are none. */
export default function RelatedDocumentsSection({
  documentId,
}: RelatedDocumentsSectionProps) {
  const { t } = useLocale();
  const { data } = useDocumentRelatedQuery(documentId);

  if (!data?.items.length) return null;

  return (
    <SectionAccordion
      sections={[
        {
          value: RELATED_SECTION,
          title: t("documents.related"),
          content: <RelatedCards items={data.items} />,
        },
      ]}
      defaultOpen={[RELATED_SECTION]}
    />
  );
}
