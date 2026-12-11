import { readdirSync, readFileSync } from "node:fs";
import { join, relative, resolve } from "node:path";
import { describe, expect, it } from "vitest";

/** Keys that only the retired translation popover read; L5b removed the last caller. */
const POPOVER_KEYS = [
  "documents.translation_open",
  "documents.translation_error",
] as const;

/** The seven locales that ship a fallback bundle. */
const BUNDLE_COUNT = 7;

const APPS_DIR = resolve(__dirname, "../../../..");
const BUNDLE_DIR = __dirname;
const SEED_DIR = resolve(APPS_DIR, "api/scripts/seed_data/translations");
const WEB_SRC = resolve(APPS_DIR, "web/src");
const SELF = join(BUNDLE_DIR, "popover-keys.test.ts");

type Tree = { [section: string]: unknown };

/** True when the ``section.name`` key of a locale file is present. */
function hasKey(tree: Tree, key: string): boolean {
  const [section, name] = key.split(".");
  const block = tree[section];
  return typeof block === "object" && block !== null && name in block;
}

function jsonFiles(dir: string): string[] {
  return readdirSync(dir)
    .filter((name) => name.endsWith(".json"))
    .map((name) => join(dir, name));
}

/** True when the file at ``file`` names either popover key as text. */
function mentionsPopoverKey(file: string): boolean {
  const text = readFileSync(file, "utf8");
  return POPOVER_KEYS.some((key) => text.includes(key));
}

function filesUnder(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    return entry.isDirectory() ? filesUnder(path) : [path];
  });
}

describe("popover translation keys", () => {
  it("test_popover_keys_absent_from_every_bundle", () => {
    const bundles = jsonFiles(BUNDLE_DIR);
    const seeds = jsonFiles(SEED_DIR);
    expect(bundles).toHaveLength(BUNDLE_COUNT);
    expect(seeds.length).toBeGreaterThan(0);

    const offenders = [...bundles, ...seeds].flatMap((file) => {
      const tree = JSON.parse(readFileSync(file, "utf8")) as Tree;
      return POPOVER_KEYS.filter((key) => hasKey(tree, key)).map(
        (key) => `${relative(APPS_DIR, file)}: ${key}`,
      );
    });

    expect(offenders).toEqual([]);
  });

  it("test_no_production_code_uses_popover_keys", () => {
    const files = filesUnder(WEB_SRC);
    expect(files.length).toBeGreaterThan(0);

    const callers = files.filter(
      (file) => file !== SELF && mentionsPopoverKey(file),
    );

    expect(callers.map((file) => relative(APPS_DIR, file))).toEqual([]);
  });
});
