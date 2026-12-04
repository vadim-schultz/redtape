import { screen } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";

import { neighbourFixture } from "../../../../test/candidateFixtures";
import { renderWithProviders } from "../../../../test/renderWithProviders";
import NeighbourCard from "./NeighbourCard";

beforeEach(() => window.localStorage.setItem("locale", "en"));

it("neighbour card falls back to the excerpt without a description", () => {
  renderWithProviders(
    <NeighbourCard neighbour={neighbourFixture({ description: null })} />,
  );

  expect(
    screen.getByText("Please bring your birth certificate."),
  ).toBeInTheDocument();
});

it("neighbour card shows the description instead of the excerpt", () => {
  renderWithProviders(<NeighbourCard neighbour={neighbourFixture()} />);

  expect(
    screen.getByText("Issued by the registry office."),
  ).toBeInTheDocument();
  expect(screen.queryByText(/Please bring/)).toBeNull();
});

it("neighbour card links to the neighbour's own page", () => {
  renderWithProviders(<NeighbourCard neighbour={neighbourFixture()} />);

  expect(screen.getByRole("link")).toHaveAttribute("href", "/candidates/n1");
});

it("neighbour card · the card fills its fixed-height wrapper", () => {
  const { container } = renderWithProviders(
    <NeighbourCard neighbour={neighbourFixture()} />,
  );

  const card = container.querySelector(".chakra-card__root")!;

  expect(getComputedStyle(card).height).toBe("100%");
});

it("neighbour card · has one link and no nested anchor", () => {
  renderWithProviders(<NeighbourCard neighbour={neighbourFixture()} />);

  const links = screen.getAllByRole("link");

  expect(links).toHaveLength(1);
  expect(links[0].querySelector("a")).toBeNull();
});
