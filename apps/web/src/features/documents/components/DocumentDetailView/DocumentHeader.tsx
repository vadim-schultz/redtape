import { Flex, Text } from "@chakra-ui/react";

import EntityHeader from "../../../../components/data-display/EntityHeader";
import type { CompletenessFlags } from "../../../../components/data-display/CompletenessChips";
import { RatingBadge } from "../../../../components/data-display/RatingBadge";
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

interface HeaderMetaProps {
  rating: number | null | undefined;
  steps: CompletenessFlags | null | undefined;
  categories: CategoryTag[];
}

/** The rating badge, then the tags; nothing when neither is present, so the header keeps no gap. */
function HeaderMeta({ rating, steps, categories }: HeaderMetaProps) {
  if (rating == null && categories.length === 0) return null;

  return (
    <Flex align="center" gap={2} wrap="wrap">
      {rating == null ? null : (
        <RatingBadge rating={rating} flags={steps ?? null} similarity={null} />
      )}
      <DocumentTags categories={categories} />
    </Flex>
  );
}

/** The title, the description when present, then the rating badge and the tags. */
export default function DocumentHeader({
  title,
  lang,
  description,
  categories = [],
  rating,
  steps,
}: DocumentHeaderProps) {
  return (
    <EntityHeader
      title={title}
      lang={lang}
      description={
        description ? <Text color="text.secondary">{description}</Text> : null
      }
      meta={
        <HeaderMeta rating={rating} steps={steps} categories={categories} />
      }
    />
  );
}
