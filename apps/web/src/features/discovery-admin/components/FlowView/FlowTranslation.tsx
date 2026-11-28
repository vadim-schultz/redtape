import { Stack, Text } from "@chakra-ui/react";

import SectionCard from "../../../../components/data-display/SectionCard";
import { useLocale } from "../../../../contexts/LocaleContext";
import { formatNumber } from "../../../../utils/format/formatNumber";
import type { FlowTranslation as Translation } from "../../types";
import { snapshotGroup } from "../../utils/flowGroups";
import MetricTable from "../coverage/MetricTable";
import TranslationCoverageTable from "../coverage/TranslationCoverageTable";

export interface FlowTranslationProps {
  translation: Translation;
}

/** The card and page-snapshot translation of each locale, or one note while no candidate or snapshot exists. */
export default function FlowTranslation({ translation }: FlowTranslationProps) {
  const context = useLocale();
  const { t, locale } = context;

  if (translation.denominator === 0 && translation.snapshot_denominator === 0) {
    return (
      <SectionCard title={t("discovery_admin.flow.translation_title")}>
        <Text fontSize="sm" color="muted">
          {t("discovery_admin.flow.translation_empty")}
        </Text>
      </SectionCard>
    );
  }

  return (
    <Stack gap={4}>
      <TranslationCoverageTable coverage={translation} />
      <SectionCard title={t("discovery_admin.flow.snapshot_title")}>
        <Stack gap={3}>
          <Text fontSize="sm" color="muted">
            {t("discovery_admin.flow.snapshot_denominator", {
              count: formatNumber(translation.snapshot_denominator, locale),
            })}
          </Text>
          <MetricTable group={snapshotGroup(translation, context)} />
        </Stack>
      </SectionCard>
    </Stack>
  );
}
