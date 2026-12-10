import { Card } from "@chakra-ui/react";

import EntityCard from "../../../../../components/data-display/EntityCard";
import type { RequirementRead } from "../../../types";

export interface RequirementItemProps {
  requirement: RequirementRead;
}

export default function RequirementItem({ requirement }: RequirementItemProps) {
  const { required_document: doc, notes } = requirement;

  return (
    <EntityCard
      link={{ href: `/documents/${doc.id}` }}
      title={<Card.Title textStyle="subsectionHeader">{doc.title}</Card.Title>}
      description={
        notes ? <Card.Description mt={1}>{notes}</Card.Description> : null
      }
    />
  );
}
