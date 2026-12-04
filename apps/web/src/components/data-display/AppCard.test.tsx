import { screen } from "@testing-library/react";
import {
  Link as RouterLink,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import { expect, it } from "vitest";

import { renderWithProviders } from "../../test/renderWithProviders";
import AppCard from "./AppCard";

it("AppCard · renders its content inside a card with elevation", () => {
  renderWithProviders(<AppCard>Hello</AppCard>);

  const card = screen.getByText("Hello").closest(".chakra-card__root")!;

  expect(getComputedStyle(card).boxShadow).toBe("var(--chakra-shadows-card)");
});

it("AppCard · a linked card exposes one overlay link named by its label", () => {
  renderWithProviders(
    <AppCard to="/x" label="Open X">
      Hello
    </AppCard>,
  );

  const link = screen.getByRole("link", { name: "Open X" });
  const card = link.closest(".chakra-card__root")!;

  expect(screen.getAllByRole("link")).toHaveLength(1);
  expect(link).toHaveAttribute("href", "/x");
  expect(link).toBeEmptyDOMElement();
  expect(card.firstElementChild).toBe(link);
  expect(getComputedStyle(link).position).toBe("absolute");
  expect(getComputedStyle(card).position).toBe("relative");
  expect(getComputedStyle(link).top).toBe("0px");
  expect(getComputedStyle(link).right).toBe("0px");
  expect(getComputedStyle(link).bottom).toBe("0px");
  expect(getComputedStyle(link).left).toBe("0px");
});

it("AppCard · without a label the link is named by the card content", () => {
  renderWithProviders(<AppCard to="/x">Hello</AppCard>);

  expect(screen.getByRole("link", { name: "Hello" })).toHaveAttribute(
    "href",
    "/x",
  );
});

it("AppCard · a label without a destination creates no link", () => {
  renderWithProviders(<AppCard label="Open X">Hello</AppCard>);

  expect(screen.queryByRole("link")).not.toBeInTheDocument();
  expect(document.querySelector("[aria-labelledby]")).toBeNull();
});

function renderLinkedCardWithControls() {
  return renderWithProviders(
    <Routes>
      <Route
        path="/"
        element={
          <AppCard to="/x" label="Open X">
            <RouterLink to="/chip">Chip</RouterLink>
            <button type="button">Act</button>
          </AppCard>
        }
      />
      <Route path="/x" element={<p>card page</p>} />
      <Route path="/chip" element={<p>chip page</p>} />
    </Routes>,
  );
}

it("AppCard · a control inside a linked card keeps its own target", async () => {
  const { user } = renderLinkedCardWithControls();
  const chip = screen.getByRole("link", { name: "Chip" });

  expect(screen.getByRole("button", { name: "Act" }).closest("a")).toBeNull();
  expect(getComputedStyle(chip).position).toBe("relative");
  expect(getComputedStyle(chip).zIndex).toBe("1");

  await user.click(chip);

  expect(screen.getByText("chip page")).toBeInTheDocument();
  expect(screen.queryByText("card page")).not.toBeInTheDocument();
});

it("AppCard · the overlay link is the first tab stop", async () => {
  const { user } = renderLinkedCardWithControls();

  await user.tab();
  expect(screen.getByRole("link", { name: "Open X" })).toHaveFocus();

  await user.tab();
  expect(screen.getByRole("link", { name: "Chip" })).toHaveFocus();
});

it("AppCard · a linked card animates on hover with theme tokens", () => {
  renderWithProviders(<AppCard to="/x">Hello</AppCard>);

  const card = screen.getByText("Hello").closest(".chakra-card__root")!;
  const style = getComputedStyle(card);

  expect(style.transitionDuration).toBe("var(--chakra-durations-normal)");
  expect(style.transitionTimingFunction).toBe("var(--chakra-easings-ease-out)");
});

it("AppCard · a static card is not a link and has no hover motion", () => {
  renderWithProviders(<AppCard>Hello</AppCard>);

  const card = screen.getByText("Hello").closest(".chakra-card__root")!;

  expect(screen.queryByRole("link")).not.toBeInTheDocument();
  expect(getComputedStyle(card).transitionDuration).not.toBe(
    "var(--chakra-durations-normal)",
  );
});

function StateProbe() {
  return <p>{JSON.stringify(useLocation().state)}</p>;
}

function renderCardToProbe(state?: unknown) {
  return renderWithProviders(
    <Routes>
      <Route
        path="/"
        element={
          <AppCard to="/x" state={state}>
            Go
          </AppCard>
        }
      />
      <Route path="/x" element={<StateProbe />} />
    </Routes>,
  );
}

it("AppCard · a linked card hands its state to the destination", async () => {
  const { user } = renderCardToProbe({ fromList: true });

  await user.click(screen.getByRole("link"));

  expect(screen.getByText('{"fromList":true}')).toBeInTheDocument();
});

it("AppCard · a linked card without state leaves the destination state empty", async () => {
  const { user } = renderCardToProbe();

  await user.click(screen.getByRole("link"));

  expect(screen.getByText("null")).toBeInTheDocument();
});
