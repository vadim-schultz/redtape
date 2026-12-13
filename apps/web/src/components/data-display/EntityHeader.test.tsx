import { screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { renderWithProviders } from "../../test/renderWithProviders";
import EntityHeader from "./EntityHeader";

it("test_entity_header_renders_title_and_meta", () => {
  renderWithProviders(
    <EntityHeader title="Passport" meta={<span>Category A</span>} />,
  );

  expect(
    screen.getByRole("heading", { level: 1, name: "Passport" }),
  ).toBeInTheDocument();
  expect(screen.getByText("Category A")).toBeInTheDocument();
});

it("test_entity_header_without_meta_omits_the_meta_row", () => {
  const { container } = renderWithProviders(<EntityHeader title="Passport" />);

  expect(container.querySelector("[data-entity-header-meta]")).toBeNull();
});

it("test_header_title_carries_the_text_locale", () => {
  renderWithProviders(<EntityHeader title="Passport" lang="en" />);

  expect(
    screen.getByRole("heading", { level: 1, name: "Passport" }),
  ).toHaveAttribute("lang", "en");
});

it("test_header_without_text_locale_sets_no_lang", () => {
  renderWithProviders(<EntityHeader title="Passport" />);

  expect(
    screen.getByRole("heading", { level: 1, name: "Passport" }),
  ).not.toHaveAttribute("lang");
});
