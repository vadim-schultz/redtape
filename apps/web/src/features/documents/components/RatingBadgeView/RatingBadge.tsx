import { chakra, Popover, Portal, Status } from "@chakra-ui/react";
import { useState } from "react";

import type { CompletenessFlags } from "../../../../components/data-display/CompletenessChips/types";
import { useLocale } from "../../../../contexts/LocaleContext";
import { RATING_PALETTE, ratingBand } from "../../utils/ratingBand";

export interface RatingBadgeProps {
  rating: number;
  flags: CompletenessFlags | null;
  similarity: number | null;
}

/** A status dot for a rating band; hover, focus or click opens the detail popover. */
export default function RatingBadge({ rating }: RatingBadgeProps) {
  const { t } = useLocale();
  const [open, setOpen] = useState(false);
  const band = ratingBand(rating);
  const label = t("documents.rating_aria", {
    band: t(`documents.rating_${band}`),
  });

  return (
    <Popover.Root
      open={open}
      onOpenChange={({ open: next }) => setOpen(next)}
      size="xs"
      positioning={{ placement: "bottom" }}
      autoFocus={false}
      lazyMount
      unmountOnExit
    >
      <Popover.Trigger asChild>
        <chakra.button
          type="button"
          aria-label={label}
          display="inline-flex"
          alignItems="center"
          cursor="pointer"
          onMouseEnter={() => setOpen(true)}
          onMouseLeave={() => setOpen(false)}
          onFocus={() => setOpen(true)}
          onBlur={() => setOpen(false)}
          onClick={(event) => {
            event.preventDefault();
            setOpen(true);
          }}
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
          <Popover.Content
            onMouseEnter={() => setOpen(true)}
            onMouseLeave={() => setOpen(false)}
            backgroundColor="surface.overlay"
            borderWidth="1px"
            borderColor="border"
            shadow="dropdown"
          >
            <Popover.Body />
          </Popover.Content>
        </Popover.Positioner>
      </Portal>
    </Popover.Root>
  );
}
