import { Stack } from "@chakra-ui/react";

import { useLocale } from "../../../contexts/LocaleContext";
import type { CompletenessFlags } from "./types";
import { FLAG_LABELS } from "./flagLabels";
import FlagChip from "./FlagChip";

export interface CompletenessChipsProps {
  flags: CompletenessFlags;
  /** `vertical` stacks the chips as a checklist; the default is a wrapping row. */
  orientation?: "horizontal" | "vertical";
}

const LAYOUTS = {
  horizontal: { direction: "row" },
  vertical: { direction: "column", align: "flex-start" },
} as const;

/** The four completeness flags as labelled chips; shared by the list and the item page. */
export default function CompletenessChips({
  flags,
  orientation = "horizontal",
}: CompletenessChipsProps) {
  const { t } = useLocale();

  return (
    <Stack
      as="ul"
      listStyle="none"
      {...LAYOUTS[orientation]}
      wrap="wrap"
      gap={1}
    >
      {FLAG_LABELS.map(([flag, labelKey]) => (
        <FlagChip key={flag} label={t(labelKey)} present={flags[flag]} />
      ))}
    </Stack>
  );
}
