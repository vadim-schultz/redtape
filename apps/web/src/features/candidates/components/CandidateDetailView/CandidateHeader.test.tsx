import { screen } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";

import {
  candidateDetailFixture,
  translationSummaryFixture,
} from "../../../../test/candidateFixtures";
import { renderWithProviders } from "../../../../test/renderWithProviders";
import CandidateHeader from "./CandidateHeader";

beforeEach(() => window.localStorage.setItem("locale", "en"));

it("candidate detail renders header, description and attribution", () => {
  renderWithProviders(<CandidateHeader candidate={candidateDetailFixture()} />);

  expect(
    screen.getByRole("heading", { level: 1, name: "Passport" }),
  ).toBeInTheDocument();
  expect(screen.getByText("Proof of identity.")).toBeInTheDocument();
  expect(
    screen.getByText("From the source page: Apply for a passport"),
  ).toBeInTheDocument();
  expect(screen.getByText("Identity")).toBeInTheDocument();
  expect(screen.getByText("Identity").closest("a")).toHaveAttribute(
    "href",
    "/documents?category=identity-and-documents",
  );
});

it("candidate detail omits an absent description", () => {
  const candidate = candidateDetailFixture({
    description: null,
    description_source: null,
  });
  renderWithProviders(<CandidateHeader candidate={candidate} />);

  expect(screen.getByRole("heading", { name: "Passport" })).toBeInTheDocument();
  expect(screen.queryByRole("blockquote")).toBeNull();
  expect(screen.queryByText(/From the source page/)).toBeNull();
});

it("candidate detail keeps the served title as the level-one heading when a translation exists", () => {
  renderWithProviders(
    <CandidateHeader
      candidate={candidateDetailFixture({
        translation: translationSummaryFixture(),
      })}
    />,
  );

  expect(
    screen.getByRole("heading", { level: 1, name: "Passport" }),
  ).toBeVisible();
  expect(screen.getByText("Proof of identity.")).toBeVisible();
});

it("candidate detail has no translation button when a translation exists", () => {
  renderWithProviders(
    <CandidateHeader
      candidate={candidateDetailFixture({
        translation: translationSummaryFixture(),
      })}
    />,
  );

  expect(screen.queryByRole("button", { name: "Show translation" })).toBeNull();
});

it("candidate detail has no translation trigger without a translation", () => {
  renderWithProviders(
    <CandidateHeader
      candidate={candidateDetailFixture({ translation: null })}
    />,
  );

  expect(screen.queryByRole("button", { name: "Show translation" })).toBeNull();
});

it("test_candidate_header_title_carries_the_text_locale", () => {
  renderWithProviders(
    <CandidateHeader
      candidate={candidateDetailFixture({ text_locale: "en" })}
    />,
  );

  expect(
    screen.getByRole("heading", { level: 1, name: "Passport" }),
  ).toHaveAttribute("lang", "en");
});

it("test_candidate_header_without_text_locale_sets_no_lang", () => {
  renderWithProviders(<CandidateHeader candidate={candidateDetailFixture()} />);

  expect(
    screen.getByRole("heading", { level: 1, name: "Passport" }),
  ).not.toHaveAttribute("lang");
});
