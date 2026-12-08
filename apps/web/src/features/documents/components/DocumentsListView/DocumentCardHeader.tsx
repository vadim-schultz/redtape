import { Card, Flex } from "@chakra-ui/react";

import { TranslationPopover } from "../../../../components/data-display/TranslationPopover";
import { cardIdsAreCandidates } from "../../services/documentSource";
import type { DocumentSummary } from "../../types";
import { RatingBadge } from "../RatingBadgeView";

export interface DocumentCardHeaderProps {
  document: DocumentSummary;
}

/** The title row of a document card: the plain title, the translation trigger and the rating badge. */
export default function DocumentCardHeader({
  document,
}: DocumentCardHeaderProps) {
  return (
    <Flex align="flex-start" gap={3} wrap="wrap">
      <Card.Title textStyle="subsectionHeader" flex="1 1 12rem">
        {document.title}
      </Card.Title>
      {/* A resolved card's id is a document id, which the candidate translation route cannot serve.
          Translation for resolved cards waits for an API field that carries the candidate id (D14). */}
      {cardIdsAreCandidates ? (
        <TranslationPopover
          candidateId={document.id}
          summary={document.translation}
          label={document.title}
        />
      ) : null}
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
