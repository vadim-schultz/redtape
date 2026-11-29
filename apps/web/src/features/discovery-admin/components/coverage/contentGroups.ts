import type { DiscoveryLlmOutcomes } from "../../types";
import {
  labelledRows,
  metricGroup,
  type MetricContext,
  type MetricGroup,
} from "./metricModel";

const LLM_OUTCOMES: (keyof DiscoveryLlmOutcomes)[] = [
  "extracted",
  "no_documents",
  "login_wall",
  "no_content",
];

/** What the model runs produced, one row per outcome. */
export function llmGroup(
  outcomes: DiscoveryLlmOutcomes,
  context: MetricContext,
): MetricGroup {
  return metricGroup(context, {
    key: "llm",
    titleKey: "llm.title",
    headerKeys: ["col_outcome", "col_count"],
    rows: labelledRows(
      context,
      LLM_OUTCOMES.map((outcome) => [`llm.${outcome}`, outcomes[outcome]]),
    ),
  });
}
