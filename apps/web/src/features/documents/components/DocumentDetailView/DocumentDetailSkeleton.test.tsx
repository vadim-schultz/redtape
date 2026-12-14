import { screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import DocumentDetailSkeleton from "./DocumentDetailSkeleton";

/** The outline's cards in document order: the summary card and any requirement card. */
function outlineCards(container: HTMLElement): HTMLElement[] {
  return Array.from(
    container.querySelectorAll<HTMLElement>(".chakra-card__root"),
  );
}

/** The outline's skeleton blocks that sit outside every card: the section heading. */
function outlineHeadings(container: HTMLElement): HTMLElement[] {
  const cards = outlineCards(container);
  return Array.from(
    container.querySelectorAll<HTMLElement>(".chakra-skeleton"),
  ).filter((block) => !cards.some((card) => card.contains(block)));
}

/** True when `node` comes after `anchor` in document order. */
function followsIn(anchor: HTMLElement, node: HTMLElement): boolean {
  return Boolean(
    anchor.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING,
  );
}

it("DocumentDetailSkeleton · announces loading and outlines the summary card and section headings", () => {
  window.localStorage.setItem("locale", "en");
  const { container } = renderWithProviders(<DocumentDetailSkeleton />);

  const region = screen.getByRole("status", { name: "Loading..." });
  expect(region).toHaveAttribute("aria-busy", "true");
  expect(
    container.querySelectorAll(".chakra-skeleton").length,
  ).toBeGreaterThanOrEqual(5);
});

it("test_document_skeleton_outlines_the_summary_card_and_section_headings", () => {
  window.localStorage.setItem("locale", "en");
  const { container } = renderWithProviders(<DocumentDetailSkeleton />);

  const cards = outlineCards(container);
  expect(cards).toHaveLength(1);
  expect(cards[0]?.querySelectorAll(".chakra-skeleton").length).toBeGreaterThan(
    0,
  );
  expect(outlineHeadings(container)).toHaveLength(1);
});

it("test_document_skeleton_outlines_no_requirement_cards", () => {
  window.localStorage.setItem("locale", "en");
  const { container } = renderWithProviders(<DocumentDetailSkeleton />);

  const headings = outlineHeadings(container);
  const cardsBelowHeading = outlineCards(container).filter((card) =>
    headings.some((heading) => followsIn(heading, card)),
  );
  expect(cardsBelowHeading).toHaveLength(0);
});
