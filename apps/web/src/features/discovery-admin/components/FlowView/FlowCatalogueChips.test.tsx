import { screen } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import type { CatalogueSummaryChips } from "../../types";
import FlowCatalogueChips from "./FlowCatalogueChips";

beforeEach(() => window.localStorage.setItem("locale", "en"));

const catalogue: CatalogueSummaryChips = {
  total: 310,
  by_source: { govdata: 200, pvog: 110 },
  by_pipeline_stage: { T0: 210, T2: 100 },
};

it("FlowCatalogueChips shows a chip with the row count of each pipeline stage", () => {
  renderWithProviders(<FlowCatalogueChips catalogue={catalogue} />);

  const stages = screen.getByRole("group", { name: "By stage" });
  expect(stages).toHaveTextContent("T0");
  expect(stages).toHaveTextContent("210");
  expect(stages).toHaveTextContent("T2");
});

it("FlowCatalogueChips shows no stage chips when no catalogue row has a stage", () => {
  renderWithProviders(
    <FlowCatalogueChips catalogue={{ ...catalogue, by_pipeline_stage: {} }} />,
  );

  expect(
    screen.queryByRole("group", { name: "By stage" }),
  ).not.toBeInTheDocument();
});

it("FlowCatalogueChips shows a chip with the row count of each source", () => {
  renderWithProviders(<FlowCatalogueChips catalogue={catalogue} />);

  const sources = screen.getByRole("group", { name: "By source" });
  expect(sources).toHaveTextContent("govdata");
  expect(sources).toHaveTextContent("200");
  expect(sources).toHaveTextContent("pvog");
});

it("FlowCatalogueChips shows no source chips when no catalogue row has a source", () => {
  renderWithProviders(
    <FlowCatalogueChips catalogue={{ ...catalogue, by_source: {} }} />,
  );

  expect(
    screen.queryByRole("group", { name: "By source" }),
  ).not.toBeInTheDocument();
});
