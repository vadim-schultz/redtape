import { screen } from "@testing-library/react";
import { it, expect } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import DocumentHeader from "./DocumentHeader";

it("DocumentHeader · renders title and description", async () => {
  renderWithProviders(
    <DocumentHeader title="Passport" description="Government issued ID" />,
  );

  const heading = await screen.findByRole("heading", { name: "Passport" });
  const description = screen.getByText("Government issued ID");

  expect(getComputedStyle(heading).fontFamily).toBe(
    "var(--chakra-fonts-heading)",
  );
  expect(getComputedStyle(heading).fontWeight).toBe(
    "var(--chakra-font-weights-bold)",
  );
  expect(getComputedStyle(heading).color).toBe(
    "var(--chakra-colors-text-heading)",
  );
  expect(getComputedStyle(description).color).toBe(
    "var(--chakra-colors-text-secondary)",
  );
});

it("DocumentHeader · omits description node when absent", async () => {
  const { container } = renderWithProviders(
    <DocumentHeader title="Passport" />,
  );

  await screen.findByRole("heading", { name: "Passport" });

  expect(container.querySelector("p")).not.toBeInTheDocument();
});

it("DocumentHeader · shows tags when the detail has them", async () => {
  renderWithProviders(
    <DocumentHeader
      title="Passport"
      categories={[
        {
          code: "D1",
          name: "Identity",
          confidence: 1,
        },
        {
          code: "moving-house",
          name: "Moving",
          confidence: 1,
        },
      ]}
    />,
  );

  expect(await screen.findByRole("link", { name: "Identity" })).toBeVisible();
  expect(screen.getByRole("link", { name: "Moving" })).toBeVisible();
});

it("DocumentHeader · unchanged when the API omits the fields", async () => {
  renderWithProviders(<DocumentHeader title="Passport" />);

  await screen.findByRole("heading", { name: "Passport" });

  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});

it("test_document_header_title_carries_the_text_locale", async () => {
  renderWithProviders(<DocumentHeader title="Passport" lang="en" />);

  expect(
    await screen.findByRole("heading", { name: "Passport" }),
  ).toHaveAttribute("lang", "en");
});

it("test_document_header_without_text_locale_sets_no_lang", async () => {
  renderWithProviders(<DocumentHeader title="Passport" />);

  expect(
    await screen.findByRole("heading", { name: "Passport" }),
  ).not.toHaveAttribute("lang");
});
