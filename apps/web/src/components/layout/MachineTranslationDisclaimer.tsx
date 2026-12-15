import { Text } from "@chakra-ui/react";

import { useLocale } from "../../contexts/LocaleContext";
import { useLocalesQuery } from "../../hooks/useLocalesQuery";
import type { LocaleRow } from "../../services/localesApi";

/** German is the original text, so it never carries the disclaimer. */
const ORIGINAL_LOCALE = "de";

/** True for a translated locale whose strings the API flags as machine translated. */
function showsMachineDisclaimer(
  locale: string,
  rows: readonly LocaleRow[] = [],
): boolean {
  if (locale === ORIGINAL_LOCALE) return false;
  return rows.some((row) => row.code === locale && row.machine_translated);
}

/** One footer line that says the interface text may be machine translated. */
export default function MachineTranslationDisclaimer() {
  const { locale, t } = useLocale();
  const { data } = useLocalesQuery();

  if (!showsMachineDisclaimer(locale, data)) return null;

  return (
    <Text
      as="footer"
      data-testid="machine-translation-disclaimer"
      color="muted"
      textStyle="caption"
      textAlign="center"
      py={4}
    >
      {t("footer.machine_translation")}
    </Text>
  );
}
