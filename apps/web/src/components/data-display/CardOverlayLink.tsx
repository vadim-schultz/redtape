import { Link } from "@chakra-ui/react";
import { Link as RouterLink } from "react-router-dom";

/** The attributes that name an overlay link: its label, or the card body it points at. */
export type AccessibleName =
  { "aria-label": string } | { "aria-labelledby": string };

export interface CardOverlayLinkProps {
  /** Destination of the card. */
  to: string;
  /** Router state handed to the destination. */
  state?: unknown;
  /** Name of the link, computed by the card. */
  accessibleName: AccessibleName;
}

/** Render the empty link that covers a linked card and is its only tab stop. */
export default function CardOverlayLink({
  to,
  state,
  accessibleName,
}: CardOverlayLinkProps) {
  return (
    <Link
      asChild
      position="absolute"
      top="0px"
      right="0px"
      bottom="0px"
      left="0px"
      _focusVisible={{
        outline: "2px solid",
        outlineColor: "focus.ring",
        outlineOffset: "2px",
      }}
    >
      <RouterLink
        to={to}
        state={state}
        {...accessibleName}
        data-card-overlay=""
      />
    </Link>
  );
}
