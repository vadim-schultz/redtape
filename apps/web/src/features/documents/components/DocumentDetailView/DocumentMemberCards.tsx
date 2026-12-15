import { VStack } from "@chakra-ui/react";

import EntityCard from "../../../../components/data-display/EntityCard";
import type { DocumentMember } from "../../types";

export interface DocumentMemberCardsProps {
  members: DocumentMember[];
}

/** One card per candidate of the document, each linked to the candidate page. */
export default function DocumentMemberCards({
  members,
}: DocumentMemberCardsProps) {
  return (
    <VStack align="stretch" gap={3}>
      {members.map((member) => (
        <EntityCard
          key={member.id}
          title={member.title}
          description={member.description}
          link={{ href: `/candidates/${member.id}`, label: member.title }}
        />
      ))}
    </VStack>
  );
}
