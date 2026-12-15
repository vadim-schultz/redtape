import { Box, Text } from "@chakra-ui/react";

import EntityHeader from "../../../../components/data-display/EntityHeader";
import { useLocale } from "../../../../contexts/LocaleContext";
import type { CandidateDetail } from "../../types";
import { CandidateTagBadges } from "../CandidateTagBadges";

export interface CandidateHeaderProps {
  candidate: Pick<
    CandidateDetail,
    | "title"
    | "text_locale"
    | "description"
    | "description_source"
    | "categories"
  >;
}

function Description({
  text,
  source,
}: {
  text: string;
  source: string | null;
}) {
  const { t } = useLocale();

  return (
    <Box as="blockquote" borderStartWidth="3px" borderColor="border" ps={4}>
      <Text>{text}</Text>
      {source ? (
        <Text color="muted" textStyle="caption">
          {t("candidates.from_source", { source })}
        </Text>
      ) : null}
    </Box>
  );
}

/** The title, the quoted description with its attribution (omitted when absent), and the tags. */
export default function CandidateHeader({ candidate }: CandidateHeaderProps) {
  const { title, text_locale, description, description_source, categories } =
    candidate;

  return (
    <EntityHeader
      title={title}
      lang={text_locale}
      description={
        description ? (
          <Description text={description} source={description_source} />
        ) : null
      }
      meta={<CandidateTagBadges categories={categories} />}
    />
  );
}
