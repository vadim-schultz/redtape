import { defineSlotRecipe } from "@chakra-ui/react";

/** Adds the `xs` status size: a smaller dot and smaller text for the rating badge. Chakra supplies `sm`, `md` and `lg`. */
export const statusRecipe = defineSlotRecipe({
  slots: ["root", "indicator"],
  variants: {
    size: {
      xs: {
        root: { textStyle: "2xs" },
        indicator: { width: "0.5em", height: "0.5em" },
      },
    },
  },
});
