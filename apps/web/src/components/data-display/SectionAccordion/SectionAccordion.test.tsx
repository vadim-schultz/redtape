import { screen } from "@testing-library/react";
import { expect, it } from "vitest";

import { renderWithProviders } from "../../../test/renderWithProviders";
import SectionAccordion, {
  type AccordionSectionSpec,
} from "./SectionAccordion";

const SECTIONS: AccordionSectionSpec[] = [
  { value: "alpha", title: "Alpha", content: <p>Alpha body</p> },
  { value: "beta", title: "Beta", content: <p>Beta body</p> },
];

it("SectionAccordion · opens the default sections", () => {
  renderWithProviders(
    <SectionAccordion sections={SECTIONS} defaultOpen={["alpha"]} />,
  );

  expect(screen.getByText("Alpha body")).toBeVisible();
  expect(screen.getByRole("button", { name: "Beta" })).toHaveAttribute(
    "aria-expanded",
    "false",
  );
});

it("test_section_accordion_keeps_unlisted_sections_collapsed", () => {
  renderWithProviders(
    <SectionAccordion sections={SECTIONS} defaultOpen={["alpha"]} />,
  );

  expect(screen.queryByText("Beta body")).not.toBeVisible();
});
