import { Box, Heading, VStack } from "@chakra-ui/react";
import type { ReactNode } from "react";

export interface EntityHeaderProps {
  /** Page title, rendered as the level-one heading. */
  title: string;
  /** Control shown beside the title, such as a translation trigger. */
  action?: ReactNode;
  /** Quoted description below the title row. */
  description?: ReactNode;
  /** Meta row shown last, such as tags. Omitted when absent. */
  meta?: ReactNode;
}

/** Red placeholder: renders the title and always an empty meta row. */
export default function EntityHeader({ title }: EntityHeaderProps) {
  return (
    <VStack align="stretch" gap={3}>
      <Heading as="h1" textStyle="pageTitle">
        {title}
      </Heading>
      <Box data-entity-header-meta="" />
    </VStack>
  );
}
