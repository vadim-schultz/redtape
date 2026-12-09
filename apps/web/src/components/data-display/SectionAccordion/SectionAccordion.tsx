import { Accordion } from "@chakra-ui/react";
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

/** Red placeholder: opens every section and ignores `defaultOpen`. */
export default function SectionAccordion({ sections }: SectionAccordionProps) {
  return (
    <Accordion.Root multiple defaultValue={sections.map((s) => s.value)}>
      {sections.map((section) => (
        <Accordion.Item key={section.value} value={section.value}>
          <Accordion.ItemTrigger>
            <span>{section.title}</span>
            <Accordion.ItemIndicator />
          </Accordion.ItemTrigger>
          <Accordion.ItemContent>{section.content}</Accordion.ItemContent>
        </Accordion.Item>
      ))}
    </Accordion.Root>
  );
}
