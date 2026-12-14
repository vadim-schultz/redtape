import { Heading, Text, VStack } from "@chakra-ui/react";

import type { CompletenessFlags } from "../../../../components/data-display/CompletenessChips";
import type { CategoryTag } from "../../../taxonomy/types";
import { DocumentTags } from "../DocumentTagsView";

export interface DocumentHeaderProps {
  title: string;
  /** BCP 47 language of the title; omitted when the response names none. */
  lang?: string;
  description?: string | null;
  categories?: CategoryTag[];
  /** The display rating in 0..1; the badge is omitted when absent. */
  rating?: number | null;
  /** The four completeness steps, shown in the badge's pop-over. */
  steps?: CompletenessFlags | null;
}

export default function DocumentHeader({
  title,
  lang,
  description,
  categories = [],
}: DocumentHeaderProps) {
  return (
    <VStack align="stretch" gap={1}>
      <Heading textStyle="pageTitle" lang={lang}>
        {title}
      </Heading>
      {description && <Text color="text.secondary">{description}</Text>}
      <DocumentTags categories={categories} />
    </VStack>
  );
}
