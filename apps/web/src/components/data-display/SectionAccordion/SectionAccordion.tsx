import { Accordion, Span } from "@chakra-ui/react";
import type { ReactNode } from "react";

export interface AccordionSectionSpec {
  /** Stable key of the section, also used in `defaultOpen`. */
  value: string;
  /** Trigger label. */
  title: string;
  /** Body shown while the section is open. */
  content: ReactNode;
}

export interface SectionAccordionProps {
  /** Sections in display order. */
  sections: AccordionSectionSpec[];
  /** Values of the sections open on first render. */
  defaultOpen?: string[];
  /** Receives the open values after each change. */
  onOpenChange?: (open: string[]) => void;
}

function SectionItem({ section }: { section: AccordionSectionSpec }) {
  return (
    <Accordion.Item value={section.value}>
      <Accordion.ItemTrigger minH="11">
        <Span flex="1">{section.title}</Span>
        <Accordion.ItemIndicator />
      </Accordion.ItemTrigger>
      <Accordion.ItemContent>{section.content}</Accordion.ItemContent>
    </Accordion.Item>
  );
}

/** Stacked disclosure sections, several open at once; the default-open values are set on first render. */
export default function SectionAccordion({
  sections,
  defaultOpen = [],
  onOpenChange,
}: SectionAccordionProps) {
  return (
    <Accordion.Root
      multiple
      defaultValue={defaultOpen}
      onValueChange={(details) => onOpenChange?.(details.value)}
    >
      {sections.map((section) => (
        <SectionItem key={section.value} section={section} />
      ))}
    </Accordion.Root>
  );
}
