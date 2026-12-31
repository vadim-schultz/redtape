import { Button, VStack } from "@chakra-ui/react";

import { useLocale } from "../../../../contexts/LocaleContext";
import { useItemUsedForLines } from "../../hooks/useItemUsedForLines";
import type { ItemPage } from "../../types";

import ItemLineCards from "./ItemLineCards";

export interface ItemUsedForSectionProps {
  documentId: string;
  page: ItemPage;
}

/** The used-for lines of an item, and a button that loads the rest a window at a time. */
export default function ItemUsedForSection({
  documentId,
  page,
}: ItemUsedForSectionProps) {
  const { t } = useLocale();
  const { lines, hasMore, loading, loadMore } = useItemUsedForLines(
    documentId,
    page,
  );

  return (
    <VStack align="stretch" gap={3}>
      <ItemLineCards lines={lines} />
      {hasMore ? (
        <Button
          alignSelf="start"
          size="sm"
          variant="outline"
          loading={loading}
          onClick={loadMore}
        >
          {t("documents.show_all", { count: page.used_for_total })}
        </Button>
      ) : null}
    </VStack>
  );
}
