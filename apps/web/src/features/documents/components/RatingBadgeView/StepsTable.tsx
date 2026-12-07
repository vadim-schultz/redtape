import { VisuallyHidden } from "@chakra-ui/react";
import { LuCheck, LuMinus } from "react-icons/lu";

import { FLAG_LABELS } from "../../../../components/data-display/CompletenessChips/flagLabels";
import type { CompletenessFlags } from "../../../../components/data-display/CompletenessChips/types";
import {
  DataTable,
  type DataTableColumn,
} from "../../../../components/data-display/DataTable";
import { useLocale } from "../../../../contexts/LocaleContext";

export interface StepsTableProps {
  flags: CompletenessFlags;
}

/** One completed step as a table row. */
interface StepRow {
  key: string;
  labelKey: string;
  present: boolean;
}

/** The four completed steps; a check marks a present step and a dash a missing one. */
export default function StepsTable({ flags }: StepsTableProps) {
  const { t } = useLocale();
  const items: readonly StepRow[] = FLAG_LABELS.map(([flag, labelKey]) => ({
    key: flag,
    labelKey,
    present: flags[flag],
  }));
  const columns: readonly DataTableColumn<StepRow, never, never>[] = [
    {
      key: "step",
      header: t("documents.steps_label"),
      render: (row) => t(row.labelKey),
    },
    {
      key: "mark",
      header: null,
      render: (row) => (row.present ? <PresentMark /> : <MissingMark />),
    },
  ];

  return (
    <DataTable
      label={t("documents.steps_label")}
      columns={columns}
      rows={{ items, getKey: (row) => row.key }}
    />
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
