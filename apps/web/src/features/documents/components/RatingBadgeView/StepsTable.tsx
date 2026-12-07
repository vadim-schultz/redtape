import { Table, VisuallyHidden } from "@chakra-ui/react";
import { LuCheck, LuMinus } from "react-icons/lu";

import type { CompletenessFlags } from "../../../../components/data-display/CompletenessChips/types";
import { FLAG_LABELS } from "../../../../components/data-display/CompletenessChips/flagLabels";
import { useLocale } from "../../../../contexts/LocaleContext";

export interface StepsTableProps {
  flags: CompletenessFlags;
}

/** The four completed steps as rows; a check marks a present step and a dash a missing one. */
export default function StepsTable({ flags }: StepsTableProps) {
  const { t } = useLocale();

  return (
    <Table.Root size="sm" aria-label={t("documents.steps_label")}>
      <Table.Body>
        {FLAG_LABELS.map(([flag, labelKey]) => (
          <Table.Row key={flag}>
            <Table.Cell>{t(labelKey)}</Table.Cell>
            <Table.Cell>
              {flags[flag] ? <PresentMark /> : <MissingMark />}
            </Table.Cell>
          </Table.Row>
        ))}
      </Table.Body>
    </Table.Root>
  );
}

/** A check for a present step, with the word `present` for assistive technology. */
function PresentMark() {
  const { t } = useLocale();

  return (
    <>
      <LuCheck aria-hidden="true" />
      <VisuallyHidden>{t("candidates.flag_present")}</VisuallyHidden>
    </>
  );
}

/** A dash for a missing step, with the word `missing` for assistive technology. */
function MissingMark() {
  const { t } = useLocale();

  return (
    <>
      <LuMinus aria-hidden="true" />
      <VisuallyHidden>{t("candidates.flag_missing")}</VisuallyHidden>
    </>
  );
}
