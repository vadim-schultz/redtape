import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

import { intlTag } from "../localeMeta";
import { pluralCategories } from "../plural";
import { fallbackBundle, flatten, type Nested } from "./index";

function readSeed(locale: string): Record<string, string> {
  const file = resolve(
    __dirname,
    `../../../../api/scripts/seed_data/translations/${locale}.json`,
  );
  return flatten(JSON.parse(readFileSync(file, "utf8")) as Nested);
}

const SEED_DIR = resolve(
  __dirname,
  "../../../../api/scripts/seed_data/translations",
);

/** Locale files of the API seed; `review.json` is the review manifest, not a locale. */
const SEED_LOCALES = readdirSync(SEED_DIR)
  .filter((name) => name.endsWith(".json") && name !== "review.json")
  .map((name) => name.replace(".json", ""));

describe("mirrored locale files", () => {
  it("has a seed file for the two bundled locales", () => {
    expect(SEED_LOCALES).toEqual(expect.arrayContaining(["de", "en"]));
  });

  it.each(SEED_LOCALES)(
    "mirrors the API seed file of %s byte for byte",
    (locale) => {
      const seed = readFileSync(resolve(SEED_DIR, `${locale}.json`), "utf8");
      const mirror = readFileSync(resolve(__dirname, `${locale}.json`), "utf8");

      expect(mirror).toBe(seed);
    },
  );

  it("has no locale file here that the API seed lacks", () => {
    const mirrored = readdirSync(__dirname)
      .filter((name) => name.endsWith(".json"))
      .map((name) => name.replace(".json", ""));

    expect(mirrored.sort()).toEqual([...SEED_LOCALES].sort());
  });
});

const CANDIDATE_KEYS = [
  "from_source",
  "flag_category",
  "flag_edges",
  "flag_snapshot",
  "flag_screenshot",
  "flag_present",
  "flag_missing",
  "ingress",
  "ingress_empty",
  "egress",
  "egress_empty",
  "optional",
  "condition_label",
  "evidence",
  "screenshot_alt",
  "screenshot_missing",
  "screenshot_fetched",
  "screenshot_history",
  "sources",
  "source_role_required",
  "source_role_form",
  "source_role_issued",
  "flow",
  "flow_summary",
  "flow_empty",
  "flow_more",
  "back_to_list",
  "not_found_title",
  "document_title",
  "document_source_link",
  "document_pending",
  "document_no_document",
  "document_candidate_not_found",
  "document_skipped",
  "document_skipped_too_short",
  "document_skipped_not_german",
  "document_truncated",
];

/** Strings only the retired /candidates list and its menu link read. */
const RETIRED_CANDIDATE_KEYS = [
  "nav.candidates",
  ...[
    "title",
    "subtitle",
    "search_label",
    "complete_only",
    "clear_filters",
    "count_one",
    "count_other",
    "empty_title",
    "empty_description",
    "empty_filtered_description",
  ].map((key) => `candidates.${key}`),
];

describe("fallback translation bundles", () => {
  it.each(["en", "de"])("matches the API seed for %s", (locale) => {
    expect(fallbackBundle(locale)).toEqual(readSeed(locale));
  });

  it.each(["en", "de"])("has no matrix keys for %s", (locale) => {
    const keys = Object.keys(fallbackBundle(locale));

    expect(keys.filter((key) => /matrix/i.test(key))).toEqual([]);
  });

  it.each([
    ["en", "Menu"],
    ["de", "Menü"],
  ])("has common.menu for %s", (locale, label) => {
    expect(fallbackBundle(locale)["common.menu"]).toBe(label);
  });

  it("falls back to English for unknown locales", () => {
    expect(fallbackBundle("fr")).toEqual(fallbackBundle("en"));
  });

  it("has every auth.* key in both fallback bundles", () => {
    const authKeys = (locale: string) =>
      Object.keys(fallbackBundle(locale))
        .filter((key) => key.startsWith("auth."))
        .sort();

    const enKeys = authKeys("en");
    expect(enKeys.length).toBeGreaterThan(0);
    expect(authKeys("de")).toEqual(enKeys);
  });

  it.each(["en", "de"])("auth.password no longer exists for %s", (locale) => {
    expect(fallbackBundle(locale)).not.toHaveProperty("auth.password");
  });

  it("has every suggest.* key in both fallback bundles", () => {
    const suggestKeys = (locale: string) =>
      Object.keys(fallbackBundle(locale))
        .filter((key) => key.startsWith("suggest."))
        .sort();

    const enKeys = suggestKeys("en");
    expect(enKeys.length).toBeGreaterThan(0);
    expect(suggestKeys("de")).toEqual(enKeys);
  });

  it("has every suggestions.* key in both fallback bundles", () => {
    const suggestionsKeys = (locale: string) =>
      Object.keys(fallbackBundle(locale))
        .filter((key) => key.startsWith("suggestions."))
        .sort();

    const enKeys = suggestionsKeys("en");
    expect(enKeys.length).toBeGreaterThan(0);
    expect(suggestionsKeys("de")).toEqual(enKeys);
  });

  it.each(["en", "de"])("resolves every candidates key for %s", (locale) => {
    const bundle = fallbackBundle(locale);

    for (const key of CANDIDATE_KEYS) {
      expect(bundle[`candidates.${key}`], key).toBeTruthy();
    }
  });

  it.each(["en", "de"])(
    "drops the candidates list strings and the menu link label for %s",
    (locale) => {
      const bundle = fallbackBundle(locale);

      for (const key of RETIRED_CANDIDATE_KEYS) {
        expect(bundle, key).not.toHaveProperty(key);
      }
    },
  );

  it("has every candidates.* key in both fallback bundles", () => {
    const candidateKeys = (locale: string) =>
      Object.keys(fallbackBundle(locale))
        .filter((key) => key.startsWith("candidates."))
        .sort();

    expect(candidateKeys("en")).toHaveLength(CANDIDATE_KEYS.length);
    expect(candidateKeys("de")).toEqual(candidateKeys("en"));
  });

  it.each([
    ["en", "Documents you need first", "Documents that need this one"],
    [
      "de",
      "Dokumente, die du zuerst brauchst",
      "Dokumente, die dieses Dokument brauchen",
    ],
  ])(
    "candidates.ingress and candidates.egress are the plain-language headings for %s",
    (locale, ingress, egress) => {
      const bundle = fallbackBundle(locale);

      expect(bundle["candidates.ingress"]).toBe(ingress);
      expect(bundle["candidates.egress"]).toBe(egress);
    },
  );

  it.each(["en", "de"])(
    "drops the ingress_subtitle and egress_subtitle keys for %s",
    (locale) => {
      const bundle = fallbackBundle(locale);

      expect(bundle).not.toHaveProperty("candidates.ingress_subtitle");
      expect(bundle).not.toHaveProperty("candidates.egress_subtitle");
    },
  );

  it("has every discovery_admin.* key in both fallback bundles", () => {
    const adminKeys = (locale: string) =>
      Object.keys(fallbackBundle(locale))
        .filter((key) => key.startsWith("discovery_admin."))
        .sort();

    expect(adminKeys("de")).toEqual(adminKeys("en"));
  });
});

const ARTIFACT_KEYS = [
  "kind_html_snapshot",
  "kind_screenshot",
  "stored_total",
].map((key) => `discovery_admin.artifacts.${key}`);

const TRANSLATION_COVERAGE_KEYS = [
  "translation_title",
  "translation_denominator",
  "col_locale",
  "col_translated",
  "col_stale",
  "col_pending",
  "col_claimed",
  "col_failed",
].map((key) => `discovery_admin.coverage.${key}`);

const NOTE_KEYS = ["login_wall", "oversize", "no_mentions", "no_extractor"].map(
  (note) => `discovery_admin.tasks.note_${note}`,
);

describe("discovery admin artifact strings", () => {
  it.each(["en", "de"])("all strings resolve in %s", (locale) => {
    const bundle = fallbackBundle(locale);

    for (const key of [
      ...ARTIFACT_KEYS,
      ...NOTE_KEYS,
      ...TRANSLATION_COVERAGE_KEYS,
    ]) {
      expect(bundle[key], key).toBeTruthy();
    }
  });

  it("translates the artifact strings instead of copying English", () => {
    const en = fallbackBundle("en");
    const de = fallbackBundle("de");

    expect(de["discovery_admin.artifacts.stored_total"]).not.toBe(
      en["discovery_admin.artifacts.stored_total"],
    );
  });
});

/** Meter strings the admin pages no longer read. A seed that still holds one is stale. */
const REMOVED_METER_KEYS = [
  "artifacts.budget_usage",
  "artifacts.budget_exhausted",
  "artifacts.budget_r2_class_a",
  "artifacts.budget_r2_class_b",
  "artifacts.budget_browser_seconds",
  "artifacts.budget_neurons",
  "artifacts.budget_actions_minutes",
  "artifacts.budget_azure_translator_chars",
  "artifacts.stored_of_cap",
  "artifacts.stored_nearly_full",
  "flow.spend_title",
  "flow.spend_none",
  "flow.spend_row",
  "flow.headroom",
  "flow.strip_label",
  "flow.period",
  "flow.run_stage.worker_drain",
  "flow.run_stage.embed",
  "flow.run_stage.translate",
  "flow.run_stage.snapshot_translate",
].map((key) => `discovery_admin.${key}`);

/** The quota wording of the flow page, which names a provider quota and not an allotment. */
const PROVIDER_QUOTA_STRINGS: Record<"en" | "de", Record<string, string>> = {
  en: {
    "discovery_admin.flow.detail_empty":
      "Select a stage to see its last run and its failures.",
    "discovery_admin.flow.state.budget_stopped.label": "Quota stopped",
    "discovery_admin.flow.state.budget_stopped.description":
      "The stage stopped on a provider quota, and ready work waits.",
    "discovery_admin.flow.state.throttled.description":
      "Ready work is left, but the last run stopped on its clock or a rate limit.",
  },
  de: {
    "discovery_admin.flow.detail_empty":
      "Wählen Sie eine Stufe, um ihren letzten Lauf und ihre Fehler zu sehen.",
    "discovery_admin.flow.state.budget_stopped.label": "Kontingent erschöpft",
    "discovery_admin.flow.state.budget_stopped.description":
      "Die Stufe wurde durch ein Anbieter-Kontingent gestoppt, und bereite Arbeit wartet.",
    "discovery_admin.flow.state.throttled.description":
      "Bereite Arbeit ist vorhanden, der letzte Lauf endete aber an seiner Uhr oder einem Ratenlimit.",
  },
};

describe("provider quota and removed meter strings", () => {
  it.each(["en", "de"] as const)(
    "names a provider quota, not an allotment, in %s",
    (locale) => {
      const bundle = fallbackBundle(locale);

      for (const [key, value] of Object.entries(
        PROVIDER_QUOTA_STRINGS[locale],
      )) {
        expect(bundle[key], key).toBe(value);
      }
    },
  );

  it.each(SEED_LOCALES)(
    "holds no removed meter key in the seed of %s",
    (locale) => {
      const keys = Object.keys(readSeed(locale));

      expect(keys.filter((key) => REMOVED_METER_KEYS.includes(key))).toEqual(
        [],
      );
    },
  );
});

const DOCUMENT_KEYS = [
  ...["title", "extracted", "no_documents", "login_wall", "no_content"].map(
    (key) => `coverage.llm.${key}`,
  ),
  "tasks.note_no_content",
  "tasks.note_no_documents",
].map((key) => `discovery_admin.${key}`);

describe("discovery admin extraction strings", () => {
  it.each(["en", "de"])("all new strings resolve in %s", (locale) => {
    const bundle = fallbackBundle(locale);

    for (const key of DOCUMENT_KEYS) {
      expect(bundle[key], key).toBeTruthy();
    }
  });

  it("translates the extraction strings instead of copying English", () => {
    const en = fallbackBundle("en");
    const de = fallbackBundle("de");

    expect(de["discovery_admin.coverage.llm.title"]).not.toBe(
      en["discovery_admin.coverage.llm.title"],
    );
  });
});

const EMPTY_STATE_KEYS = ["ingress_empty", "egress_empty", "flow_empty"].map(
  (key) => `candidates.${key}`,
);

const STAGED_WORDING = /staged|vorgemerkt|hinterlegt/i;

describe("candidate empty states", () => {
  it.each(["en", "de"])(
    "carry no staged wording in the fallback or the API seed for %s",
    (locale) => {
      const bundle = fallbackBundle(locale);
      const seed = readSeed(locale);

      for (const key of EMPTY_STATE_KEYS) {
        expect(bundle[key], key).toBeTruthy();
        expect(bundle[key], key).not.toMatch(STAGED_WORDING);
        expect(seed[key], key).not.toMatch(STAGED_WORDING);
      }
    },
  );
});

/** Item page strings that every locale file holds; plural forms are added per locale below. */
const ITEM_PAGE_KEYS = [
  "documents.needs",
  "documents.used_for",
  "documents.services",
  "documents.level_federal",
  "documents.form",
  "documents.source_link",
  "documents.show_all",
];

it.each(SEED_LOCALES)("resolves every item page key for %s", (locale) => {
  const bundle = flatten(
    JSON.parse(
      readFileSync(resolve(__dirname, `${locale}.json`), "utf8"),
    ) as Nested,
  );
  const countForms = pluralCategories(intlTag(locale)).map(
    (category) => `documents.service_count_${category}`,
  );

  for (const key of [...ITEM_PAGE_KEYS, ...countForms]) {
    expect(bundle[key], key).toBeTruthy();
  }
});
