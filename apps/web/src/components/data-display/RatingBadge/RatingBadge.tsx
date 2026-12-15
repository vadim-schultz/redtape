import { chakra, Popover, Portal, Status } from "@chakra-ui/react";

import type { CompletenessFlags } from "../CompletenessChips/types";
import { useLocale } from "../../../contexts/LocaleContext";
import { RATING_PALETTE, ratingBand } from "../../../utils/ratingBand";
import RatingPopoverBody from "./RatingPopoverBody";
import { useHoverOpen } from "./useHoverOpen";

export interface RatingBadgeProps {
  rating: number;
  flags: CompletenessFlags | null;
  similarity: number | null;
}

/** Popover settings shared by every rating badge; the `xs` size is Chakra's built-in. */
const POPOVER_PROPS = {
  size: "xs",
  positioning: { placement: "bottom" },
  autoFocus: false,
  // Zag moves focus back to the trigger on close. The trigger's onFocus would
  // then reopen the popover, so focus is not restored.
  restoreFocus: false,
  lazyMount: true,
} as const;

/** Surface of the detail popover, the same overlay as the translation popover. */
const CONTENT_STYLE = {
  backgroundColor: "surface.overlay",
  borderWidth: "1px",
  borderColor: "border",
  shadow: "dropdown",
} as const;

type HoverContentProps = ReturnType<typeof useHoverOpen>["contentProps"];

/** The detail popover's content, portalled out of the card and kept open by the hover handlers. */
function RatingDetail({
  flags,
  similarity,
  contentProps,
}: Pick<RatingBadgeProps, "flags" | "similarity"> & {
  contentProps: HoverContentProps;
}) {
  return (
    <Portal>
      <Popover.Positioner>
        <Popover.Content {...contentProps} {...CONTENT_STYLE}>
          <Popover.Body>
            <RatingPopoverBody flags={flags} similarity={similarity} />
          </Popover.Body>
        </Popover.Content>
      </Popover.Positioner>
    </Portal>
  );
}

/** A status dot for a rating band; hover, focus or click opens the detail popover. */
export default function RatingBadge({
  rating,
  flags,
  similarity,
}: RatingBadgeProps) {
  const { t } = useLocale();
  const { open, onOpenChange, triggerProps, contentProps } = useHoverOpen();
  const band = ratingBand(rating);
  const label = t("documents.rating_aria", {
    band: t(`documents.rating_${band}`),
  });

  return (
    <Popover.Root {...POPOVER_PROPS} open={open} onOpenChange={onOpenChange}>
      <Popover.Trigger asChild>
        <chakra.button
          type="button"
          aria-label={label}
          display="inline-flex"
          alignItems="center"
          cursor="pointer"
          {...triggerProps}
        >
          <Status.Root
            as="span"
            // @ts-expect-error Chakra types omit the xs size that theme/recipes/status.ts adds.
            size="xs"
            colorPalette={RATING_PALETTE[band]}
          >
            <Status.Indicator />
          </Status.Root>
        </chakra.button>
      </Popover.Trigger>
      <RatingDetail
        flags={flags}
        similarity={similarity}
        contentProps={contentProps}
      />
    </Popover.Root>
  );
}
