import { screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { renderWithProviders } from "../../../test/renderWithProviders";
import type { LocaleRow } from "../../../services/localesApi";
import { system } from "../../../theme";
import LanguageMenuRow from "./LanguageMenuRow";

const GERMAN: LocaleRow = {
  code: "de",
  name_native: "Deutsch",
  name_english: "German",
  flag_emoji: "🇩🇪",
  enabled: true,
  completeness_pct: 100,
  machine_translated: false,
};

const ENGLISH: LocaleRow = {
  code: "en",
  name_native: "English",
  name_english: "English",
  flag_emoji: "🇬🇧",
  enabled: true,
  completeness_pct: 100,
  machine_translated: false,
};

const TURKISH: LocaleRow = {
  code: "tr",
  name_native: "Türkçe",
  name_english: "Turkish",
  flag_emoji: "🇹🇷",
  enabled: true,
  completeness_pct: 100,
  machine_translated: true,
};

const POLISH_DISABLED: LocaleRow = {
  code: "pl",
  name_native: "Polski",
  name_english: "Polish",
  flag_emoji: "🇵🇱",
  enabled: false,
  completeness_pct: 100,
  machine_translated: true,
};

beforeEach(() => {
  window.localStorage.clear();
  window.localStorage.setItem("locale", "en");
});
afterEach(() => vi.unstubAllGlobals());

function stubRequests(locales: LocaleRow[]) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input?: unknown) => {
      const url = String(input);
      if (url.includes("/api/v1/translations")) {
        return new Response(JSON.stringify({ translations: {} }));
      }
      if (url.includes("/api/v1/locales")) {
        return new Response(JSON.stringify(locales));
      }
      return new Response("", { status: 503 });
    }),
  );
}

function renderRow(onLocaleSelected = vi.fn()) {
  const view = renderWithProviders(
    <LanguageMenuRow onLocaleSelected={onLocaleSelected} />,
  );
  return { ...view, onLocaleSelected };
}

/** A rem length in px, at the 16 px root. */
function remInPx(length: unknown): number {
  return parseFloat(String(length)) * 16;
}

it("Row · renders_each_enabled_locale_as_flag_button_named_by_native_name", async () => {
  stubRequests([GERMAN, ENGLISH, POLISH_DISABLED]);
  renderRow();

  const german = await screen.findByRole("button", { name: "Deutsch" });
  const english = screen.getByRole("button", { name: "English" });
  expect(german.textContent).toBe("🇩🇪");
  expect(english.textContent).toBe("🇬🇧");
  expect(screen.getAllByRole("button")).toHaveLength(2);
  expect(
    screen.queryByRole("button", { name: "Polski" }),
  ).not.toBeInTheDocument();
});

it("Row · shows_no_locale_code_and_no_machine_note", async () => {
  stubRequests([GERMAN, ENGLISH, TURKISH]);
  renderRow();

  const turkish = await screen.findByRole("button", { name: "Türkçe" });
  expect(within(turkish).queryByText("TR")).not.toBeInTheDocument();
  expect(screen.queryByText("Machine translated")).not.toBeInTheDocument();
});

it("Row · the accessible name is the native name, not the code", async () => {
  stubRequests([GERMAN, ENGLISH]);
  renderRow();

  const german = await screen.findByRole("button", { name: "Deutsch" });
  expect(german.textContent).toBe("🇩🇪");
  expect(screen.queryByRole("button", { name: "DE" })).not.toBeInTheDocument();
});

it("Row · selecting a locale calls setLocale, and the current one has aria-pressed", async () => {
  stubRequests([GERMAN, ENGLISH]);
  const { user, onLocaleSelected } = renderRow();

  expect(
    await screen.findByRole("button", { name: "English" }),
  ).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByRole("button", { name: "Deutsch" })).toHaveAttribute(
    "aria-pressed",
    "false",
  );

  await user.click(screen.getByRole("button", { name: "Deutsch" }));

  await waitFor(() => expect(window.localStorage.getItem("locale")).toBe("de"));
  expect(onLocaleSelected).toHaveBeenCalledTimes(1);
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "Deutsch" })).toHaveAttribute(
      "aria-pressed",
      "true",
    ),
  );
});

it("Row · the button is at least 44 px high", async () => {
  stubRequests([GERMAN, ENGLISH]);
  renderRow();

  const german = await screen.findByRole("button", { name: "Deutsch" });
  // jsdom keeps the size token as a variable, so the theme supplies its value.
  expect(getComputedStyle(german).minHeight).toBe("var(--chakra-sizes-11)");
  expect(remInPx(system.token("sizes.11"))).toBeGreaterThanOrEqual(44);
});

it("Row · a locale without flag_emoji shows its native name as text", async () => {
  stubRequests([{ ...GERMAN, flag_emoji: null }, ENGLISH]);
  renderRow();

  const german = await screen.findByRole("button", { name: "Deutsch" });
  expect(german.textContent).toBe("Deutsch");
});
