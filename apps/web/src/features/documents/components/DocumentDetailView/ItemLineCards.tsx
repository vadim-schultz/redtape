import { Badge, Text, VStack, Wrap } from "@chakra-ui/react";

import EntityCard from "../../../../components/data-display/EntityCard";
import { useLocale } from "../../../../contexts/LocaleContext";
import type { ItemLine } from "../../types";
import { levelText } from "../../utils/levelName";

import EvidenceLine from "./EvidenceLine";

export interface ItemLineCardsProps {
  lines: ItemLine[];
}

/** One card per line of a needs or uses list, linked to its item when it has one. */
export default function ItemLineCards({ lines }: ItemLineCardsProps) {
  return (
    <VStack align="stretch" gap={3}>
      {lines.map((line, index) => (
        <ItemLineCard key={`${index}-${line.title}`} line={line} />
      ))}
    </VStack>
  );
}

function ItemLineCard({ line }: { line: ItemLine }) {
  const { t } = useLocale();

  return (
    <EntityCard
      title={<Text fontWeight="semibold">{line.title}</Text>}
      description={
        <VStack align="stretch" gap={3}>
          {line.evidence.map((evidence, index) => (
            <EvidenceLine key={index} evidence={evidence} />
          ))}
        </VStack>
      }
      meta={
        <Wrap gap={2} align="center">
          {line.levels.map((level) => (
            <Badge key={level} size="sm" variant="subtle">
              {levelText(level, t("documents.level_federal"))}
            </Badge>
          ))}
          <Text fontSize="sm" color="fg.muted">
            {t("documents.service_count", { count: line.service_count })}
          </Text>
        </Wrap>
      }
      link={
        line.item_id
          ? { href: `/documents/${line.item_id}`, label: line.title }
          : undefined
      }
    />
  );
}
