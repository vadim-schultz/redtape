import { Card } from "@chakra-ui/react";
import { screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { renderWithProviders } from "../../test/renderWithProviders";
import EntityCard from "./EntityCard";

it("EntityCard · renders title, description and link", () => {
  renderWithProviders(
    <EntityCard
      title={<Card.Title>Passport</Card.Title>}
      description={<Card.Description>Issued by the registry.</Card.Description>}
      link={{ href: "/documents/p1", label: "Open passport" }}
    />,
  );

  expect(screen.getByRole("heading", { name: "Passport" })).toBeInTheDocument();
  expect(screen.getByText("Issued by the registry.")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Open passport" })).toHaveAttribute(
    "href",
    "/documents/p1",
  );
});

it("EntityCard · without href is not a link", () => {
  const { container } = renderWithProviders(
    <EntityCard
      title={<Card.Title>Passport</Card.Title>}
      description={<Card.Description>Issued by the registry.</Card.Description>}
    />,
  );

  expect(container.querySelector("a")).toBeNull();
});
