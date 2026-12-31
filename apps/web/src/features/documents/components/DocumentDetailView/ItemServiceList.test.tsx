import { screen } from "@testing-library/react";
import { it, expect } from "vitest";

import { renderWithProviders } from "../../../../test/renderWithProviders";
import type { ItemService } from "../../types";
import ItemServiceList from "./ItemServiceList";

const SERVICE: ItemService = {
  title: "Personalausweis beantragen",
  level: "DE",
  source_url: null,
  title_translated: "Apply for an identity card",
};

it("ItemServiceList · shows the translated service title beside the German", async () => {
  window.localStorage.setItem("locale", "en");
  renderWithProviders(<ItemServiceList services={[SERVICE]} />);

  expect(await screen.findByText("Personalausweis beantragen")).toHaveAttribute(
    "lang",
    "de",
  );
  expect(screen.getByText("Apply for an identity card")).toHaveAttribute(
    "lang",
    "en",
  );
});

it("ItemServiceList · shows only the German title without a translation", async () => {
  window.localStorage.setItem("locale", "en");
  renderWithProviders(
    <ItemServiceList services={[{ ...SERVICE, title_translated: null }]} />,
  );

  expect(
    await screen.findByText("Personalausweis beantragen"),
  ).toBeInTheDocument();
  expect(
    screen.queryByText("Apply for an identity card"),
  ).not.toBeInTheDocument();
});
