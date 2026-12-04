import { Card, Link } from "@chakra-ui/react";
import type { ReactNode } from "react";
import { Link as RouterLink } from "react-router-dom";

import { hoverMotion } from "../../theme/transitions";

export interface AppCardProps {
  /** When set, the whole card is a link and lifts on hover. */
  to?: string;
  /** Router state handed to the destination, so it can tell where the visitor came from. */
  state?: unknown;
  /** Accessible name of the overlay link. */
  label?: string;
  children: ReactNode;
}

const CARD_SURFACE = { bg: "surface.base", shadow: "card" } as const;

const LIFT_ON_HOVER = {
  shadow: "elevated",
  transform: "translateY(-2px)",
} as const;

/** Lifts each link and button in a linked card above the overlay, so each keeps its target. */
const CHILD_CONTROLS_ABOVE_OVERLAY = {
  "& a:not([data-card-overlay]), & button": { position: "relative", zIndex: 1 },
} as const;

/** The empty link that covers a linked card and is its only tab stop. */
function CardOverlayLink({
  to,
  state,
  label,
}: Required<Pick<AppCardProps, "to">> & Pick<AppCardProps, "state" | "label">) {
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
        aria-label={label}
        data-card-overlay=""
      />
    </Link>
  );
}

function LinkedCard({
  to,
  state,
  label,
  children,
}: Required<Pick<AppCardProps, "to" | "children">> &
  Pick<AppCardProps, "state" | "label">) {
  return (
    <Card.Root
      {...CARD_SURFACE}
      position="relative"
      transitionProperty="box-shadow, transform"
      {...hoverMotion}
      _hover={LIFT_ON_HOVER}
      css={CHILD_CONTROLS_ABOVE_OVERLAY}
    >
      <CardOverlayLink to={to} state={state} label={label} />
      <Card.Body>{children}</Card.Body>
    </Card.Root>
  );
}

function StaticCard({ children }: { children: ReactNode }) {
  return (
    <Card.Root {...CARD_SURFACE}>
      <Card.Body>{children}</Card.Body>
    </Card.Root>
  );
}

/** The one card look: the document list and the detail page both use it. */
export default function AppCard({ to, state, label, children }: AppCardProps) {
  if (to)
    return (
      <LinkedCard to={to} state={state} label={label}>
        {children}
      </LinkedCard>
    );
  return <StaticCard>{children}</StaticCard>;
}
