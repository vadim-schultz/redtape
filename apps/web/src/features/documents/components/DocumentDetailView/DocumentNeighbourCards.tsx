import { VStack } from "@chakra-ui/react";

import EntityCard from "../../../../components/data-display/EntityCard";
import type { DocumentNeighbour } from "../../types";

export interface DocumentNeighbourCardsProps {
  items: DocumentNeighbour[];
}

/** One card per neighbouring document, each linked to its own page. */
export default function DocumentNeighbourCards({
  items,
}: DocumentNeighbourCardsProps) {
  return (
    <VStack align="stretch" gap={3}>
      {items.map((item) => (
        <EntityCard
          key={item.id}
          title={item.title}
          description={item.procedure_title}
          link={{ href: `/documents/${item.id}`, label: item.title }}
        />
      ))}
    </VStack>
  );
}
