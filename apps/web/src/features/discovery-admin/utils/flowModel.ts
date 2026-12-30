import {
  layoutGraph,
  type GraphLayout,
} from "../../../components/data-display/FlowGraph";
import type { DiscoveryFlowResponse, FlowStage } from "../types";

/**
 * The positions of the stages and edges, or null when the flow cannot be laid out (a cycle, or an edge to an
 * unknown stage). A null layout is shown as an error rather than crashing the page.
 */
export function flowLayout(flow: DiscoveryFlowResponse): GraphLayout | null {
  try {
    return layoutGraph(
      flow.stages.map(({ id }) => ({ id })),
      flow.edges.map(({ from, to, manual_only }) => ({
        from,
        to,
        dashed: manual_only,
      })),
    );
  } catch {
    return null;
  }
}

/** The stages in the layout's topological order, which is the order the list and the reading order use. */
export function orderedStages(
  stages: readonly FlowStage[],
  layout: GraphLayout,
): FlowStage[] {
  const byId = new Map(stages.map((stage) => [stage.id, stage]));
  return layout.nodes.flatMap(({ id }) => byId.get(id) ?? []);
}
