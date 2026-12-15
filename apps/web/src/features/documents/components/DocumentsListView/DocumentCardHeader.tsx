import { Card, Flex } from "@chakra-ui/react";

import { RatingBadge } from "../../../../components/data-display/RatingBadge";
import type { DocumentSummary } from "../../types";

export interface DocumentCardHeaderProps {
  document: DocumentSummary;
}

/** The title row of a document card: the plain title and the rating badge. */
export default function DocumentCardHeader({
  document,
}: DocumentCardHeaderProps) {
  return (
    <Flex align="flex-start" gap={3} wrap="wrap">
      <Card.Title
        textStyle="subsectionHeader"
        flex="1 1 12rem"
        lang={document.text_locale}
      >
        {document.title}
      </Card.Title>
      {/* The badge reads the API's rating, which the API derives from the discounted confidence
          (apps/api/app/features/documents/domain/card.py). So a one-member document shows the same
          band as its candidate (I2). It must not read `confidence`, which skips the completeness flags. */}
      <RatingBadge
        rating={document.rating}
        flags={document.flags}
        similarity={document.similarity}
      />
    </Flex>
  );
}
