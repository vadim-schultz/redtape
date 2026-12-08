import { Card } from "@chakra-ui/react";

import AppCard from "../../../../components/data-display/AppCard";
import type { DocumentSummary } from "../../types";
import { documentDetailPath } from "../../services/documentSource";
import DocumentCardHeader from "./DocumentCardHeader";
import DocumentTagBadges from "./DocumentTagBadges";

export interface DocumentCardProps {
  document: DocumentSummary;
}

/** One listed document: title, description, tags and score rings, linking to its item page. */
export default function DocumentCard({ document }: DocumentCardProps) {
  return (
    <AppCard
      to={documentDetailPath(document.id)}
      state={{ fromList: true }}
      label={document.title}
    >
      <DocumentCardHeader document={document} />
      {document.description ? (
        <Card.Description mt={1}>{document.description}</Card.Description>
      ) : null}
      <DocumentTagBadges tags={document.tags} />
    </AppCard>
  );
}
