import { Badge, HStack, Link, Text, VStack } from "@chakra-ui/react";

import { useLocale } from "../../../../contexts/LocaleContext";
import type { ItemService } from "../../types";
import { levelText } from "../../utils/levelName";

export interface ItemServiceListProps {
  services: ItemService[];
}

/** The services behind an item, each with its level and, when it has one, its source link. */
export default function ItemServiceList({ services }: ItemServiceListProps) {
  const { locale, t } = useLocale();

  return (
    <VStack align="stretch" gap={2}>
      {services.map((service, index) => (
        <HStack key={`${index}-${service.title}`} gap={3} wrap="wrap">
          <Text lang="de">{service.title}</Text>
          {service.title_translated ? (
            <Text lang={locale} color="fg.muted">
              {service.title_translated}
            </Text>
          ) : null}
          <Badge size="sm" variant="subtle">
            {levelText(service.level, t("documents.level_federal"))}
          </Badge>
          {service.source_url ? (
            <Link
              href={service.source_url}
              target="_blank"
              rel="noreferrer"
              color="text.link"
            >
              {t("documents.source_link")}
            </Link>
          ) : null}
        </HStack>
      ))}
    </VStack>
  );
}
