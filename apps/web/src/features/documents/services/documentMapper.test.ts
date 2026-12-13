import { describe, expect, it } from "vitest";

import {
  candidateFixture,
  candidatePage,
  translationSummaryFixture,
} from "../../../test/candidateFixtures";
import {
  toDocumentCardListResponse,
  toDocumentListResponse,
  toDocumentSummary,
} from "./documentMapper";
import { documentCardFixture } from "../documentCardFixture";

describe("text locale", () => {
  it("test_mapper_carries_the_text_locale_of_each_card", () => {
    const resolved = toDocumentCardListResponse({
      items: [documentCardFixture({ text_locale: "ru" })],
      total: 1,
      offset: 0,
      limit: 20,
    });

    expect(resolved.items[0].text_locale).toBe("ru");
    expect(
      toDocumentSummary(candidateFixture({ text_locale: "pl" })).text_locale,
    ).toBe("pl");
  });

  it("test_mapper_without_text_locale_maps_none", () => {
    const resolved = toDocumentCardListResponse({
      items: [documentCardFixture()],
      total: 1,
      offset: 0,
      limit: 20,
    });

    expect(resolved.items[0].text_locale).toBeUndefined();
    expect(toDocumentSummary(candidateFixture()).text_locale).toBeUndefined();
  });
});

describe("mapper", () => {
  it("maps similarity and search_mode", () => {
    const page = toDocumentListResponse({
      ...candidatePage([candidateFixture({ similarity: 0.62 })]),
      search_mode: "hybrid",
    });

    expect(page.search_mode).toBe("hybrid");
    expect(page.items[0].similarity).toBe(0.62);
  });

  it("defaults a missing similarity to null and a missing mode to browse", () => {
    const page = toDocumentListResponse(candidatePage([candidateFixture()]));

    expect(page.search_mode).toBe("browse");
    expect(page.items[0].similarity).toBeNull();
  });

  it("keeps a null similarity null in hybrid mode", () => {
    const page = toDocumentListResponse({
      ...candidatePage([candidateFixture({ similarity: null })]),
      search_mode: "hybrid",
    });

    expect(page.items[0].similarity).toBeNull();
  });

  it.each(["keyword", "browse"] as const)(
    "drops a stray similarity outside hybrid mode (%s)",
    (mode) => {
      const page = toDocumentListResponse({
        ...candidatePage([candidateFixture({ similarity: 0.9 })]),
        search_mode: mode,
      });

      expect(page.items[0].similarity).toBeNull();
    },
  );

  it("summarises one card without a mode as a browse card", () => {
    expect(toDocumentSummary(candidateFixture()).similarity).toBeNull();
  });

  it("maps the translation summary of a card", () => {
    const summary = translationSummaryFixture({ stale: true });

    const mapped = toDocumentSummary(
      candidateFixture({ translation: summary }),
    );

    expect(mapped.translation).toEqual(summary);
  });

  it("maps a card without the translation field, as older APIs send it, to null", () => {
    expect(toDocumentSummary(candidateFixture()).translation).toBeNull();
    expect(
      toDocumentSummary(candidateFixture({ translation: null })).translation,
    ).toBeNull();
  });

  it("documentMapper · a card maps its rating and flags", () => {
    const flags = {
      has_category: true,
      has_edges: false,
      has_snapshot: true,
      has_screenshot: false,
    };

    const mapped = toDocumentSummary(candidateFixture({ rating: 0.83, flags }));

    expect(mapped.rating).toBe(0.83);
    expect(mapped.flags).toEqual(flags);
  });

  it("documentMapper · an older API payload keeps working", () => {
    const withScore = toDocumentSummary(
      candidateFixture({ confidence: 0.8, score: 0.61 }),
    );
    const withConfidence = toDocumentSummary(
      candidateFixture({ confidence: 0.8 }),
    );

    expect(withScore.rating).toBe(0.61);
    expect(withConfidence.rating).toBe(0.8);
    expect(withScore.flags).toBeNull();
  });
});

describe("document cards", () => {
  it("keeps the API rating and discounted confidence of a card", () => {
    const page = toDocumentCardListResponse({
      items: [documentCardFixture({ confidence: 0.5, rating: 0.42 })],
      total: 1,
      offset: 0,
      limit: 20,
    });

    expect(page.search_mode).toBe("browse");
    expect(page.items[0]).toMatchObject({
      id: "d-1",
      confidence: 0.5,
      rating: 0.42,
      similarity: null,
      translation: null,
    });
  });

  it("a resolved card links to its document page", () => {
    const page = toDocumentCardListResponse({
      items: [documentCardFixture({ id: "d-7" })],
      total: 1,
      offset: 0,
      limit: 20,
    });

    expect(page.items[0].detailPath).toBe("/documents/d-7");
  });

  it("a resolved card drops a translation, since its id is not a candidate id", () => {
    const page = toDocumentCardListResponse({
      items: [
        documentCardFixture({ translation: translationSummaryFixture() }),
      ],
      total: 1,
      offset: 0,
      limit: 20,
    });

    expect(page.items[0].translation).toBeNull();
  });

  it("a candidate card links to its candidate page", () => {
    expect(toDocumentSummary(candidateFixture({ id: "c9" })).detailPath).toBe(
      "/candidates/c9",
    );
  });
});
