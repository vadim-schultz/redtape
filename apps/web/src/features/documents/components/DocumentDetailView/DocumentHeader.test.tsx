import { screen, within } from "@testing-library/react";
import { it, expect } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import DocumentHeader from "./DocumentHeader";

const STEPS = {
  has_category: true,
  has_edges: false,
  has_snapshot: true,
  has_screenshot: true,
};

it("test_document_header_shows_the_rating_badge_and_the_steps", async () => {
  window.localStorage.setItem("locale", "en");
  const { user } = renderWithProviders(
    <DocumentHeader title="Passport" rating={0.6} steps={STEPS} />,
  );

  expect(
    await screen.findByRole("heading", { name: "Passport" }),
  ).toBeVisible();
  const badge = screen.getByRole("button", { name: "Rating: fair" });
  await user.hover(badge);
  const table = await screen.findByRole("table", { name: "Steps" });

  // The first row is the table header; the four step rows follow it.
  expect(within(table).getAllByRole("row").slice(1)).toHaveLength(4);
});

it("test_document_header_without_a_rating_shows_no_badge", async () => {
  window.localStorage.setItem("locale", "en");
  renderWithProviders(<DocumentHeader title="Passport" steps={STEPS} />);

  expect(
    await screen.findByRole("heading", { name: "Passport" }),
  ).toBeVisible();
  expect(screen.queryByRole("button", { name: /^Rating:/ })).toBeNull();
  expect(screen.queryByRole("table", { name: "Steps" })).toBeNull();
});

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
