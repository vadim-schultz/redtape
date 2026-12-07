import { Table, VisuallyHidden } from "@chakra-ui/react";
import { LuCheck, LuMinus } from "react-icons/lu";

import type { CompletenessFlags } from "../../../../components/data-display/CompletenessChips/types";
import { useLocale } from "../../../../contexts/LocaleContext";

export interface StepsTableProps {
  flags: CompletenessFlags;
}

const STEPS = [
  ["has_category", "candidates.flag_category"],
  ["has_edges", "candidates.flag_edges"],
  ["has_snapshot", "candidates.flag_snapshot"],
  ["has_screenshot", "candidates.flag_screenshot"],
] as const satisfies readonly (readonly [keyof CompletenessFlags, string])[];

/** The four completed steps as rows; a check marks a present step and a dash a missing one. */
export default function StepsTable({ flags }: StepsTableProps) {
  const { t } = useLocale();

  return (
    <Table.Root size="sm" aria-label={t("documents.steps_label")}>
      <Table.Body>
        {STEPS.map(([flag, labelKey]) => (
          <Table.Row key={flag}>
            <Table.Cell>{t(labelKey)}</Table.Cell>
            <Table.Cell>
              <StepMark present={flags[flag]} />
            </Table.Cell>
          </Table.Row>
        ))}
      </Table.Body>
    </Table.Root>
  );
}

/** The mark for one step, with its state as text for assistive technology. */
function StepMark({ present }: { present: boolean }) {
  const { t } = useLocale();

  if (present) {
    return (
      <>
        <LuCheck aria-hidden="true" />
        <VisuallyHidden>{t("candidates.flag_present")}</VisuallyHidden>
      </>
    );
  }
  return (
    <>
      <LuMinus aria-hidden="true" />
      <VisuallyHidden>{t("candidates.flag_missing")}</VisuallyHidden>
    </>
  );
}
