import { screen } from "@testing-library/react";
import { beforeEach, expect, it } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import AliasChips from "./AliasChips";

beforeEach(() => window.localStorage.setItem("locale", "en"));

const TITLE = "Residency Registration";

it("test_alias_chips_show_other_names", () => {
  renderWithProviders(
    <AliasChips
      title={TITLE}
      aliases={[
        { text: "Anmeldung", text_locale: "de" },
        { text: "Melderegister", text_locale: "de" },
      ]}
    />,
  );

  expect(screen.getByText("Also called")).toBeInTheDocument();
  expect(screen.getByText("Anmeldung")).toHaveAttribute("lang", "de");
  expect(screen.getByText("Melderegister")).toBeInTheDocument();
});

it("test_alias_equal_to_title_is_not_shown", () => {
  const { unmount } = renderWithProviders(
    <AliasChips
      title={TITLE}
      aliases={[
        { text: TITLE, text_locale: "en" },
        { text: "Anmeldung", text_locale: "de" },
      ]}
    />,
  );

  expect(screen.getByText("Anmeldung")).toBeInTheDocument();
  expect(screen.queryByText(TITLE)).toBeNull();
  unmount();

  renderWithProviders(
    <AliasChips title={TITLE} aliases={[{ text: TITLE, text_locale: "en" }]} />,
  );
  expect(screen.queryByText("Also called")).toBeNull();
});
