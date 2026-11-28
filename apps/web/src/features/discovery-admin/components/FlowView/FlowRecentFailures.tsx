import { Stack, Text } from "@chakra-ui/react";

import { useLocale } from "../../../../contexts/LocaleContext";
import { formatDateTime } from "../../../../utils/format/formatDate";
import type { FlowFailure } from "../../types";
import TaskResultNote from "../TaskResultNote";

export interface FlowRecentFailuresProps {
  failures: FlowFailure[];
}

/** One failed task: its target, its kind and source, its attempt count, its update time and its result note. */
function FailureItem({ failure }: { failure: FlowFailure }) {
  const { t, locale } = useLocale();

  return (
    <Stack as="li" gap={1} fontSize="sm">
      <Text wordBreak="break-all">{failure.target_url}</Text>
      <Text fontSize="xs">
        {t("discovery_admin.flow.failure_meta", {
          kind: failure.kind,
          source: failure.source,
        })}
      </Text>
      <Text fontSize="xs" color="muted">
        {t("discovery_admin.flow.failure_attempts", {
          count: failure.attempt_count,
        })}
      </Text>
      <Text fontSize="xs" color="muted">
        {t("discovery_admin.flow.failure_updated", {
          time: formatDateTime(failure.updated_at, locale),
        })}
      </Text>
      {failure.result_note ? (
        <TaskResultNote note={failure.result_note} />
      ) : null}
    </Stack>
  );
}

/** The newest failed tasks of one stage as a list, or the no-failures note when it has none. */
export default function FlowRecentFailures({
  failures,
}: FlowRecentFailuresProps) {
  const { t } = useLocale();
  if (failures.length === 0) {
    return (
      <Text fontSize="sm" color="muted">
        {t("discovery_admin.coverage.no_failures")}
      </Text>
    );
  }

  return (
    <Stack gap={2}>
      <Text fontSize="sm" fontWeight="medium">
        {t("discovery_admin.flow.recent_failures")}
      </Text>
      <Stack as="ul" gap={3} listStyleType="none" m={0} p={0}>
        {failures.map((failure) => (
          <FailureItem key={failure.id} failure={failure} />
        ))}
      </Stack>
    </Stack>
  );
}
