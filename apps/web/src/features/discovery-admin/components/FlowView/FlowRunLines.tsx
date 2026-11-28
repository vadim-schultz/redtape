import { Text } from "@chakra-ui/react";

import { useLocale } from "../../../../contexts/LocaleContext";
import { EMPTY_VALUE } from "../../../../utils/emptyValue";
import { formatDateTime } from "../../../../utils/format/formatDate";
import { formatRelativeTime } from "../../../../utils/format/formatRelativeTime";
import type { FlowLastRun } from "../../types";
import { translateOrRaw } from "../../utils/translateOrRaw";

/** The age of the newest run, or "no run recorded" for a stage that has none. Never a made-up run. */
export function RunAge({ run }: { run: FlowLastRun | null }) {
  const { t, locale } = useLocale();
  if (!run) {
    return (
      <Text fontSize="xs" color="muted">
        {t("discovery_admin.flow.no_run")}
      </Text>
    );
  }
  const age = formatRelativeTime(run.started_at, locale);
  return (
    <Text fontSize="xs">{t("discovery_admin.flow.last_run", { age })}</Text>
  );
}

/** Why the newest run stopped, when it recorded a reason. */
export function StopReason({ run }: { run: FlowLastRun | null }) {
  const { t } = useLocale();
  if (!run?.stop_reason) return null;
  const reason = translateOrRaw(
    t,
    `discovery_admin.flow.stop_reasons.${run.stop_reason}`,
    run.stop_reason,
  );
  return (
    <Text fontSize="xs" color="muted">
      {t("discovery_admin.flow.stop_reason", { reason })}
    </Text>
  );
}

/** The status of the newest run in words. Nothing for a stage with no run. */
export function RunStatus({ run }: { run: FlowLastRun | null }) {
  const { t } = useLocale();
  if (!run) return null;
  const status = translateOrRaw(
    t,
    `discovery_admin.flow.run_status.${run.status}`,
    run.status,
  );
  return (
    <Text fontSize="xs">
      {t("discovery_admin.flow.run_status_line", { status })}
    </Text>
  );
}

/** When the newest run finished, or the empty value while it has not. Nothing for a stage with no run. */
export function RunFinished({ run }: { run: FlowLastRun | null }) {
  const { t, locale } = useLocale();
  if (!run) return null;
  const time = run.finished_at
    ? formatDateTime(run.finished_at, locale)
    : EMPTY_VALUE;
  return (
    <Text fontSize="xs">
      {t("discovery_admin.flow.run_finished", { time })}
    </Text>
  );
}
