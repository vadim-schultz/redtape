import { screen } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";

import { renderWithProviders } from "../../../test/renderWithProviders";
import DocumentStateNote from "./DocumentStateNote";

beforeEach(() => window.localStorage.setItem("locale", "en"));

it.each([
  ["pending", "This page is being translated. Check back later."],
  ["no_document", "No procedure page with text is linked to this candidate."],
  ["candidate_not_found", "This candidate could not be found."],
  ["skipped", "This page was not translated."],
  ["skipped_too_short", "This page has too little text to translate."],
  [
    "skipped_not_german",
    "This page is not in German, so it was not translated.",
  ],
  [
    "truncated",
    "The German page was too long, so only its beginning is translated.",
  ],
] as const)(
  "DocumentStateNote · renders the text of the %s note",
  (note, text) => {
    renderWithProviders(<DocumentStateNote note={note} />);

    expect(screen.getByText(text)).toBeVisible();
  },
);
