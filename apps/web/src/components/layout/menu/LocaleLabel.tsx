import type { LocaleRow } from "../../../services/localesApi";

interface LocaleLabelProps {
  entry: LocaleRow;
}

/** The locale's flag, or its native name when the locale has no flag (D8). */
export default function LocaleLabel({ entry }: LocaleLabelProps) {
  if (!entry.flag_emoji) return <span>{entry.name_native}</span>;
  return <span aria-hidden="true">{entry.flag_emoji}</span>;
}
