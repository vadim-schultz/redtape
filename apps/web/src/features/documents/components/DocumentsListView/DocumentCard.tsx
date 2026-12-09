import { Card } from "@chakra-ui/react";

import EntityCard from "../../../../components/data-display/EntityCard";
import type { DocumentSummary } from "../../types";
import DocumentCardHeader from "./DocumentCardHeader";
import DocumentTagBadges from "./DocumentTagBadges";

export interface DocumentCardProps {
  document: DocumentSummary;
}

/** One listed document: title, description, tags and score rings, linking to its item page. */
export default function DocumentCard({ document }: DocumentCardProps) {
  return (
    <EntityCard
      link={{
        href: document.detailPath ?? `/candidates/${document.id}`,
        state: { fromList: true },
        label: document.title,
      }}
      title={<DocumentCardHeader document={document} />}
      description={
        document.description ? (
          <Card.Description mt={1}>{document.description}</Card.Description>
        ) : null
      }
      meta={<DocumentTagBadges tags={document.tags} />}
    />
  );
}
