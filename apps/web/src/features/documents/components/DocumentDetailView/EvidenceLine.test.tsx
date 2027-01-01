import { screen } from "@testing-library/react";
import { it, expect } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import type { ItemEvidence } from "../../types";
import EvidenceLine from "./EvidenceLine";

const SOURCE_URL = "https://www.bund.example/ausweis";

const TRANSLATED: ItemEvidence = {
  text: "Geburtsurkunde vorlegen",
  condition: null,
  level: "DE",
  service_title: "Personalausweis beantragen",
  source_url: SOURCE_URL,
  form_url: null,
  translation: {
    text: "Present the birth certificate",
    condition: null,
    service_title: null,
  },
};

it("EvidenceLine · shows the translation beside the German source", async () => {
  window.localStorage.setItem("locale", "en");
  renderWithProviders(<EvidenceLine evidence={TRANSLATED} />);

  const german = await screen.findByText("Geburtsurkunde vorlegen");
  expect(german).toHaveAttribute("lang", "de");
  const translation = screen.getByText("Present the birth certificate");
  expect(translation).toHaveAttribute("lang", "en");
  expect(screen.getByRole("link")).toHaveAttribute("href", SOURCE_URL);
});

it("EvidenceLine · shows only German for a line without a translation", async () => {
  window.localStorage.setItem("locale", "en");
  renderWithProviders(
    <EvidenceLine evidence={{ ...TRANSLATED, translation: null }} />,
  );

  expect(await screen.findByText("Geburtsurkunde vorlegen")).toHaveAttribute(
    "lang",
    "de",
  );
  expect(
    screen.queryByText("Present the birth certificate"),
  ).not.toBeInTheDocument();
  expect(screen.getByRole("link")).toHaveAttribute("href", SOURCE_URL);
});
