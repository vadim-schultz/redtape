import { useState, type MouseEvent as ReactMouseEvent } from "react";

/**
 * Open state of the detail popover. Hover, focus and click open it; blur,
 * mouse-leave and dismiss close it. The click handler calls `preventDefault`,
 * because Zag skips its own toggle for a default-prevented click, so a click
 * never closes a popover that the hover opened.
 */
export function useHoverOpen() {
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
