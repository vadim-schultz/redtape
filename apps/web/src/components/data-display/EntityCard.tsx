import type { ReactNode } from "react";

import AppCard from "./AppCard";

export interface EntityCardLink {
  /** Destination of the whole card. */
  href: string;
  /** Router state handed to the destination. */
  state?: unknown;
  /** Accessible name of the overlay link. */
  label?: string;
}

export interface EntityCardProps {
  /** Title row of the card, rendered as given. */
  title: ReactNode;
  /** Optional description block below the title. */
  description?: ReactNode;
  /** Optional slot below the text, such as tags or metadata. */
  meta?: ReactNode;
  /** When set, the whole card is one link to this destination. */
  link?: EntityCardLink;
}

/** The shared card: title, description and meta slots, linked as a whole when `link` is set. */
export default function EntityCard({
  title,
  description,
  meta,
  link,
}: EntityCardProps) {
  return (
    <AppCard to={link?.href} state={link?.state} label={link?.label}>
      {title}
      {description}
      {meta}
    </AppCard>
  );
}
