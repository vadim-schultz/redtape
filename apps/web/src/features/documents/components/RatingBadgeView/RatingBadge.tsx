import { chakra, Popover, Portal, Status } from "@chakra-ui/react";
import { useState, type MouseEvent as ReactMouseEvent } from "react";

import type { CompletenessFlags } from "../../../../components/data-display/CompletenessChips/types";
import { useLocale } from "../../../../contexts/LocaleContext";
import { RATING_PALETTE, ratingBand } from "../../../../utils/ratingBand";
import RatingPopoverBody from "./RatingPopoverBody";

export interface RatingBadgeProps {
  rating: number;
  flags: CompletenessFlags | null;
  similarity: number | null;
}

/**
 * Open state of the detail popover. Hover, focus and click open it; blur,
 * mouse-leave and dismiss close it. The click handler calls `preventDefault`,
 * because Zag skips its own toggle for a default-prevented click, so a click
 * never closes a popover that the hover opened.
 */
function useHoverOpen() {
  const [open, setOpen] = useState(false);
  const show = () => setOpen(true);
  const hide = () => setOpen(false);

  return {
    open,
    onOpenChange: ({ open: next }: { open: boolean }) => setOpen(next),
    triggerProps: {
      onMouseEnter: show,
      onMouseLeave: hide,
      onFocus: show,
      onBlur: hide,
      onClick: (event: ReactMouseEvent) => {
        event.preventDefault();
        show();
      },
    },
    contentProps: { onMouseEnter: show, onMouseLeave: hide },
  };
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
      <Portal>
        <Popover.Positioner>
          <Popover.Content {...contentProps} {...CONTENT_STYLE}>
            <Popover.Body>
              <RatingPopoverBody flags={flags} similarity={similarity} />
            </Popover.Body>
          </Popover.Content>
        </Popover.Positioner>
      </Portal>
    </Popover.Root>
  );
}
