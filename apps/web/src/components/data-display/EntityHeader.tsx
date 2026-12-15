import { Box, Flex, Heading, VStack } from "@chakra-ui/react";
import type { ReactNode } from "react";

export interface EntityHeaderProps {
  /** Page title, rendered as the level-one heading. */
  title: string;
  /** BCP 47 language of the title; omitted when the response names none, so no language is guessed. */
  lang?: string;
  /** Control shown beside the title, such as a translation trigger. */
  action?: ReactNode;
  /** Quoted description below the title row. */
  description?: ReactNode;
  /** Meta row shown last, such as tags. Omitted when absent. */
  meta?: ReactNode;
}

/** The title and the action beside it, on one wrapping row. */
function TitleRow({
  title,
  lang,
  action,
}: Pick<EntityHeaderProps, "title" | "lang" | "action">) {
  return (
    <Flex align="center" gap={2} wrap="wrap">
      <Heading as="h1" textStyle="pageTitle" lang={lang}>
        {title}
      </Heading>
      {action}
    </Flex>
  );
}

/** The meta row wraps its content without adding a box, so an empty row leaves no gap. */
function MetaRow({ children }: { children: ReactNode }) {
  return (
    <Box data-entity-header-meta="" display="contents">
      {children}
    </Box>
  );
}

/** Page header: a title row with its action, then the description, then the meta row when one is given. */
export default function EntityHeader({
  title,
  lang,
  action,
  description,
  meta,
}: EntityHeaderProps) {
  return (
    <VStack align="stretch" gap={3}>
      <TitleRow title={title} lang={lang} action={action} />
      {description}
      {meta ? <MetaRow>{meta}</MetaRow> : null}
    </VStack>
  );
}
