/** The level code of the federal level, which has no state name. */
const FEDERAL_LEVEL = "DE";

/** The official German names of the 16 states, by their two-digit code. Not translated. */
const STATE_NAMES = new Map<string, string>([
  ["01", "Schleswig-Holstein"],
  ["02", "Hamburg"],
  ["03", "Niedersachsen"],
  ["04", "Bremen"],
  ["05", "Nordrhein-Westfalen"],
  ["06", "Hessen"],
  ["07", "Rheinland-Pfalz"],
  ["08", "Baden-Württemberg"],
  ["09", "Bayern"],
  ["10", "Saarland"],
  ["11", "Berlin"],
  ["12", "Brandenburg"],
  ["13", "Mecklenburg-Vorpommern"],
  ["14", "Sachsen"],
  ["15", "Sachsen-Anhalt"],
  ["16", "Thüringen"],
]);

/** The official German name of a state code, or the code itself when no state has it. */
export function levelName(code: string): string {
  return STATE_NAMES.get(code) ?? code;
}

/** The text of a level badge: the translated federal label for `DE`, else the state name. */
export function levelText(code: string, federalLabel: string): string {
  return code === FEDERAL_LEVEL ? federalLabel : levelName(code);
}
