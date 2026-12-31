import { expect, it } from "vitest";

import { levelName } from "./levelName";

it("levelName gives the official state name", () => {
  expect(levelName("09")).toBe("Bayern");
});

it.each([
  ["01", "Schleswig-Holstein"],
  ["02", "Hamburg"],
  ["03", "Niedersachsen"],
  ["04", "Bremen"],
  ["05", "Nordrhein-Westfalen"],
  ["06", "Hessen"],
  ["07", "Rheinland-Pfalz"],
  ["08", "Baden-Württemberg"],
  ["10", "Saarland"],
  ["11", "Berlin"],
  ["12", "Brandenburg"],
  ["13", "Mecklenburg-Vorpommern"],
  ["14", "Sachsen"],
  ["15", "Sachsen-Anhalt"],
  ["16", "Thüringen"],
])("levelName names state %s as %s", (code, name) => {
  expect(levelName(code)).toBe(name);
});

it("levelName shows an unknown code as it is", () => {
  expect(levelName("17")).toBe("17");
  expect(levelName("00")).toBe("00");
  expect(levelName("DE")).toBe("DE");
});
