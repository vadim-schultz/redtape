import { describe, expect, it } from "vitest";

import { flowFixture } from "./flowFixture";

describe("flow fixture stages", () => {
  it("holds the seven live stages and no extract_page stage", () => {
    const ids = flowFixture().stages.map((stage) => stage.id);

    expect(ids).toHaveLength(7);
    expect(ids).not.toContain("extract_page");
  });
});
