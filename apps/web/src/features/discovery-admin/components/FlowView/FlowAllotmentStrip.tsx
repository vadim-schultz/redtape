import { Badge, Box, HStack, SimpleGrid, Stack, Text } from "@chakra-ui/react";

import { useLocale } from "../../../../contexts/LocaleContext";
import type { FlowAllotment } from "../../types";
import FlowAllotmentMeter from "./FlowAllotmentMeter";
import FlowSpendBar from "./FlowSpendBar";

export interface FlowAllotmentStripProps {
  allotments: FlowAllotment[];
}

/** The period the allotment's use is counted in, and an Exhausted badge once its period is used up. */
function AllotmentStatus({ allotment }: { allotment: FlowAllotment }) {
  const { t } = useLocale();

  return (
    <HStack gap={2} flexWrap="wrap" fontSize="xs" color="muted">
      <Text>
        {t("discovery_admin.flow.period", { period: allotment.period })}
      </Text>
      {allotment.exhausted ? (
        <Badge variant="subtle" colorPalette="red">
          {t("discovery_admin.artifacts.budget_exhausted")}
        </Badge>
      ) : null}
    </HStack>
  );
}

/** Every allotment with its meter and its spend. Nothing when the response has no allotments. */
export default function FlowAllotmentStrip({
  allotments,
}: FlowAllotmentStripProps) {
  const { t } = useLocale();
  if (allotments.length === 0) return null;

  return (
    <Box role="group" aria-label={t("discovery_admin.flow.strip_label")}>
      <SimpleGrid columns={{ base: 1, md: 2, xl: 3 }} gap={4}>
        {allotments.map((allotment) => (
          <Stack key={allotment.resource} gap={2}>
            <AllotmentStatus allotment={allotment} />
            <FlowAllotmentMeter allotment={allotment} />
            <FlowSpendBar allotment={allotment} />
          </Stack>
        ))}
      </SimpleGrid>
    </Box>
  );
}
