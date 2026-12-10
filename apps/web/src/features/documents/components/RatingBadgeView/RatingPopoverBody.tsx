import { Stack, Text } from "@chakra-ui/react";

import type { CompletenessFlags } from "../../../../components/data-display/CompletenessChips/types";
import { useLocale } from "../../../../contexts/LocaleContext";
import { similarityWord } from "../../../../utils/similarityWord";
import StepsTable from "./StepsTable";

export interface RatingPopoverBodyProps {
  flags: CompletenessFlags | null;
  similarity: number | null;
}

/** The popover content: the completed steps, then the match word when a similarity exists. */
export default function RatingPopoverBody({
  flags,
  similarity,
}: RatingPopoverBodyProps) {
  const { t } = useLocale();
  const word = similarityWord(similarity);

  return (
    <Stack gap={3}>
      {flags ? <StepsTable flags={flags} /> : null}
      {word ? (
        <Stack direction="row" gap={2}>
          <Text color="fg.muted">{t("documents.match_label")}</Text>
          <Text fontWeight="semibold">{t(`documents.match_${word}`)}</Text>
        </Stack>
      ) : null}
    </Stack>
  );
}
