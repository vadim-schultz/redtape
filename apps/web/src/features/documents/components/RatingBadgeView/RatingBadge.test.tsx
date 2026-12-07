import { screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";

import { emotionRules } from "../../../../test/emotionRules";
import { renderWithProviders } from "../../../../test/renderWithProviders";
import RatingBadge from "./RatingBadge";

beforeEach(() => window.localStorage.setItem("locale", "en"));

const FLAGS = {
  has_category: true,
  has_edges: false,
  has_snapshot: true,
  has_screenshot: true,
};

function renderBadge(rating: number) {
  return renderWithProviders(
    <RatingBadge rating={rating} flags={FLAGS} similarity={null} />,
  );
}

const trigger = () => screen.getByRole("button", { name: "Rating: good" });

it("RatingBadge · mouse-over opens the pop-over and mouse-leave closes it", async () => {
  const { user } = renderBadge(0.9);

  expect(screen.queryByRole("dialog")).toBeNull();
  expect(emotionRules(trigger().firstElementChild!)).toContain(
    "--chakra-colors-color-palette-solid: var(--chakra-colors-green-solid)",
  );

  await user.hover(trigger());
  expect(await screen.findByRole("dialog")).toBeVisible();

  await user.unhover(trigger());
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
});

it("RatingBadge · renders no number", async () => {
  const { user } = renderBadge(0.9);

  await user.hover(trigger());
  const dialog = await screen.findByRole("dialog");

  expect(trigger().textContent).not.toMatch(/[\d%]/);
  expect(dialog.textContent).not.toMatch(/[\d%]/);
});

it("RatingBadge · Escape closes the pop-over and focus opens it", async () => {
  const { user } = renderBadge(0.9);

  await user.tab();
  expect(trigger()).toHaveFocus();
  expect(await screen.findByRole("dialog")).toBeVisible();

  await user.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());

  await user.click(document.body);
  await user.tab();
  expect(await screen.findByRole("dialog")).toBeVisible();
});
