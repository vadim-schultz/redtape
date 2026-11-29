import { Stack, Text } from "@chakra-ui/react";

import SectionCard from "../../../../components/data-display/SectionCard";
import { useLocale } from "../../../../contexts/LocaleContext";
import type { FlowEdge } from "../../types";
import { flowStageName } from "../../utils/flowLabels";

export interface FlowEdgeRowsProps {
  edges: FlowEdge[];
}

/** One edge: the stage it runs from and to, the tasks it created in 24 h, and whether only an operator feeds it. */
function EdgeRow({ edge }: { edge: FlowEdge }) {
  const { t } = useLocale();
  const path = t("discovery_admin.flow.edge_path", {
    from: flowStageName(edge.from, t),
    to: flowStageName(edge.to, t),
  });

  return (
    <Stack as="li" gap={0} fontSize="sm">
      <Text fontWeight="medium">{path}</Text>
      <Text fontSize="xs" color="muted">
        {t("discovery_admin.flow.tasks_created", {
          count: edge.tasks_created_24h,
        })}
      </Text>
      {edge.manual_only ? (
        <Text fontSize="xs" color="muted">
          {t("discovery_admin.flow.edge_manual")}
        </Text>
      ) : null}
    </Stack>
  );
}

/** Every stage edge as a row, or nothing when the flow has no edges. */
export default function FlowEdgeRows({ edges }: FlowEdgeRowsProps) {
  const { t } = useLocale();
  if (edges.length === 0) return null;
  const title = t("discovery_admin.flow.edges_title");

  return (
    <SectionCard title={title}>
      <Stack
        as="ul"
        aria-label={title}
        gap={3}
        listStyleType="none"
        m={0}
        p={0}
      >
        {edges.map((edge) => (
          <EdgeRow key={`${edge.from}-${edge.to}`} edge={edge} />
        ))}
      </Stack>
    </SectionCard>
  );
}
