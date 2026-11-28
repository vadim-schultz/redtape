import { Badge, HStack, Stack } from "@chakra-ui/react";

import SectionCard from "../../../../components/data-display/SectionCard";
import { useLocale } from "../../../../contexts/LocaleContext";
import type { CatalogueSummaryChips } from "../../types";
import { sortedEntries } from "../coverage/metricModel";

export interface FlowCatalogueChipsProps {
  catalogue: CatalogueSummaryChips;
}

interface ChipGroupProps {
  label: string;
  counts: Partial<Record<string, number>>;
}

/** One chip per key that has rows, labelled with the key and its count. Nothing when no key has rows. */
function ChipGroup({ label, counts }: ChipGroupProps) {
  const entries = sortedEntries(counts);
  if (entries.length === 0) return null;

  return (
    <HStack role="group" aria-label={label} gap={2} flexWrap="wrap">
      {entries.map(([key, count]) => (
        <Badge key={key} variant="outline">
          {`${key}: ${count}`}
        </Badge>
      ))}
    </HStack>
  );
}

/** The catalogue rows per source and per pipeline stage, as chips. */
export default function FlowCatalogueChips({
  catalogue,
}: FlowCatalogueChipsProps) {
  const { t } = useLocale();

  return (
    <SectionCard title={t("discovery_admin.catalogue.table_label")}>
      <Stack gap={3}>
        <ChipGroup
          label={t("discovery_admin.catalogue.summary_by_source")}
          counts={catalogue.by_source}
        />
        <ChipGroup
          label={t("discovery_admin.catalogue.summary_by_stage")}
          counts={catalogue.by_pipeline_stage}
        />
      </Stack>
    </SectionCard>
  );
}
