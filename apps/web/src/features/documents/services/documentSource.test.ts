import { afterEach, beforeEach, expect, it, vi } from "vitest";

// Each test loads the source module afresh, so the module-level parse sees the stubbed variable.
beforeEach(() => vi.resetModules());
afterEach(() => vi.unstubAllEnvs());

it("accepts candidates and resolved at config parse, and reads an empty value as the default", async () => {
  const { parseDocumentsSource } = await import("./documentSource");

  expect(parseDocumentsSource("candidates")).toBe("candidates");
  expect(parseDocumentsSource("resolved")).toBe("resolved");
  expect(parseDocumentsSource("")).toBe("candidates");
  expect(parseDocumentsSource(undefined)).toBe("candidates");
});

it("rejects an unknown VITE_DOCUMENTS_SOURCE value at config parse", async () => {
  vi.stubEnv("VITE_DOCUMENTS_SOURCE", "bogus");

  await expect(import("./documentSource")).rejects.toThrow(
    /VITE_DOCUMENTS_SOURCE/,
  );
});
