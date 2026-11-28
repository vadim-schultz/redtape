import type { DiscoverySource } from "./values";

export type CatalogueSummaryChips = {
  total: number;
  by_source: Partial<Record<DiscoverySource, number>>;
  by_pipeline_stage: Record<string, number>;
};
