import { defaultConfig } from "@chakra-ui/react";
import { expect, it } from "vitest";

import { system } from "./index";

const UNREGISTERED_SEMANTIC_TOKEN = "colors.not.a.real.token";
const DEFAULT_STATUS_SIZES = ["sm", "md", "lg"] as const;

type StatusSizeStyle = {
  root?: { textStyle?: string };
  indicator?: { width?: string };
};
type StatusSizeTable = Partial<Record<string, StatusSizeStyle>>;
type TextStyleTable = Partial<
  Record<string, { value?: { fontSize?: string } }>
>;

function statusSizes(): StatusSizeTable {
  return system._config.theme?.slotRecipes?.status?.variants?.size ?? {};
}

function statusVariant(size: string): StatusSizeStyle | undefined {
  return statusSizes()[size];
}

function statusIndicatorEm(size: string): number {
  const base =
    system._config.theme?.slotRecipes?.status?.base?.indicator?.width;
  return parseFloat(String(statusVariant(size)?.indicator?.width ?? base));
}

function statusTextRem(size: string): number {
  const textStyle = statusVariant(size)?.root?.textStyle ?? "";
  const styles: TextStyleTable = system._config.theme?.textStyles ?? {};
  const fontSize = styles[textStyle]?.value?.fontSize;
  return parseFloat(String(system.token(`fontSizes.${fontSize}`)));
}

function semanticBase(path: string): unknown {
  const token = system.tokens.getByName(path);
  const conditions = token?.extensions.conditions;
  if (!conditions || typeof conditions !== "object") {
    return undefined;
  }
  return conditions.base;
}

function modeValue(path: string, key: "base" | "_dark"): string {
  const conditions = system.tokens.getByName(path)?.extensions.conditions as
    Record<string, string> | undefined;
  const ref = conditions?.[key] ?? "";
  const match = /^\{(.+)\}$/.exec(ref);
  return match ? (system.token(match[1]) as string) : ref;
}

function luminance(hex: string): number {
  const channels = [1, 3, 5].map(
    (i) => parseInt(hex.slice(i, i + 2), 16) / 255,
  );
  const [r, g, b] = channels.map((c) =>
    c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4,
  );
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

it("theme · primary.500 is Swiss red #DA291C", () => {
  expect(system.token("colors.primary.500")).toBe("#DA291C");
});

it("theme · text.heading is the same Swiss red in light and dark mode", () => {
  const heading = semanticBase("colors.text.heading") as string | undefined;
  const headingDark = system.tokens.getByName("colors.text.heading")?.extensions
    .conditions as { _dark?: string } | undefined;

  expect(heading).toBe("{colors.primary.500}");
  expect(headingDark?._dark).toBe("{colors.primary.500}");
});

it("theme · accent.500 is #EE4C7C", () => {
  expect(system.token("colors.accent.500")).toBe("#EE4C7C");
});

it("theme · light bg.canvas is #E3E2DF", () => {
  expect(semanticBase("colors.bg.canvas")).toBe("#E3E2DF");
});

it("theme · heading font token names Space Grotesk", () => {
  expect(system.token("fonts.heading")).toContain("Space Grotesk");
});

it("theme · no appTitle text style or brand font token", () => {
  const styles = system._config.theme?.textStyles ?? {};

  expect(styles).not.toHaveProperty("appTitle");
  expect(system.token("fonts.brand")).toBeUndefined();
});

it("theme · brand.mark resolves to Swiss red in light mode", () => {
  expect(modeValue("colors.brand.mark", "base")).toBe("#DA291C");
});

it("theme · brand.mark meets 3:1 contrast on nav.bg in light and dark", () => {
  const cases = [
    ["base", "#FFFFFF"],
    ["_dark", system.token("colors.gray.900") as string],
  ] as const;

  for (const [key, bg] of cases) {
    const fg = modeValue("colors.brand.mark", key);
    expect(contrast(fg, bg), key).toBeGreaterThanOrEqual(3);
  }
});

it("theme · body font token names Inter", () => {
  expect(system.token("fonts.body")).toContain("Inter");
});

it("theme · pageTitle text style is bold", () => {
  const pageTitle = system._config.theme?.textStyles?.pageTitle?.value as
    { fontWeight?: string } | undefined;

  expect(pageTitle?.fontWeight).toBe("bold");
});

it("theme · focus.ring semantic is defined", () => {
  expect(system.token("colors.focus.ring")).toBeTruthy();
});

it("theme · rejects unregistered semantic token lookup", () => {
  expect(system.tokens.getByName(UNREGISTERED_SEMANTIC_TOKEN)).toBeUndefined();
  expect(system.token(UNREGISTERED_SEMANTIC_TOKEN)).toBeUndefined();
});

it("theme · exposes the shared table and section surface roles", () => {
  const roles = [
    "colors.surface",
    "colors.border",
    "colors.table.header.bg",
    "colors.table.header.text",
    "colors.table.row.bg",
    "colors.table.border",
    "shadows.shell",
  ];

  for (const role of roles) {
    expect(system.tokens.getByName(role), role).toBeDefined();
  }
  expect(system._config.theme?.textStyles).toHaveProperty("tableHeader");
});

it("theme · the shell shadow is lighter than the card shadow and deepens in dark mode", () => {
  const conditions = (name: string) =>
    system.tokens.getByName(name)?.extensions.conditions as
      Record<string, string> | undefined;

  expect(conditions("shadows.shell")?.base).not.toBe(
    conditions("shadows.card")?.base,
  );
  expect(conditions("shadows.shell")?._dark).not.toBe(
    conditions("shadows.shell")?.base,
  );
});

it("theme · the raised token has light and dark values", () => {
  const conditions = system.tokens.getByName("shadows.raised")?.extensions
    .conditions as Record<string, string> | undefined;

  expect(conditions?.base).toBeTruthy();
  expect(conditions?._dark).toBeTruthy();
  expect(conditions?._dark).not.toBe(conditions?.base);
  expect(conditions?.base).not.toBe(
    system.tokens.getByName("shadows.card")?.extensions.conditions?.base,
  );
});

it("theme · rejects an unregistered shadow role", () => {
  expect(system.tokens.getByName("shadows.raisedRaw")).toBeUndefined();
});

it("theme · rejects an unregistered shell role", () => {
  expect(system.tokens.getByName("shadows.shellRaw")).toBeUndefined();
  expect(system._config.theme?.textStyles).not.toHaveProperty("tableHeaderRaw");
});

const CHIP_SUB_MODES = ["base", "_dark"] as const;

it("theme · the lighter sub-selection chip text meets WCAG AA on its fill in light and dark", () => {
  for (const key of CHIP_SUB_MODES) {
    const bg = modeValue("colors.chip.sub.selected.bg", key);
    const fg = modeValue("colors.chip.sub.selected.fg", key);

    expect(contrast(fg, bg), key).toBeGreaterThanOrEqual(4.5);
  }
});

it("theme · the sub-selection chip fill differs from primary.500 and from the primary solid fill", () => {
  for (const key of CHIP_SUB_MODES) {
    const bg = modeValue("colors.chip.sub.selected.bg", key);

    expect(bg, key).not.toBe(system.token("colors.primary.500"));
    expect(bg, key).not.toBe(modeValue("colors.primary.solid", key));
  }
});

it("theme · the light sub-selection fill sits between primary.100 and primary.300", () => {
  const bg = luminance(modeValue("colors.chip.sub.selected.bg", "base"));

  expect(bg).toBeGreaterThanOrEqual(
    luminance(system.token("colors.primary.300") as string),
  );
  expect(bg).toBeLessThanOrEqual(
    luminance(system.token("colors.primary.100") as string),
  );
});

it("theme · the sub-selection chip has a border role and rejects unregistered ones", () => {
  expect(
    system.tokens.getByName("colors.chip.sub.selected.border"),
  ).toBeDefined();
  expect(system.tokens.getByName("colors.chip.sub.hovered.bg")).toBeUndefined();
});

it("theme · the status recipe has an xs size with a smaller indicator and text", () => {
  expect(statusVariant("xs"), "xs size").toBeDefined();
  expect(statusIndicatorEm("xs")).toBeLessThan(statusIndicatorEm("sm"));
  expect(statusTextRem("xs")).toBeLessThan(statusTextRem("sm"));
});

it("theme · the sm, md and lg status sizes are unchanged", () => {
  const defaults = defaultConfig.theme?.slotRecipes?.status?.variants?.size;

  for (const size of DEFAULT_STATUS_SIZES) {
    expect(statusVariant(size), size).toEqual(defaults?.[size]);
  }
});
