import {
  layoutGraph,
  type GraphLayout,
} from "../../../components/data-display/FlowGraph";
import type { DiscoveryFlowResponse, FlowStage } from "../types";

/** One stage of the flow, as the board and the list show it. */
export interface FlowCard {
  stage: FlowStage;
}

/** One card per stage, in the order the response lists them. */
export function flowCards(flow: DiscoveryFlowResponse): FlowCard[] {
  return flow.stages.map((stage) => ({ stage }));
}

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

/** The cards in the layout's topological order, which is the order the list and the reading order use. */
export function orderedCards(
  cards: readonly FlowCard[],
  layout: GraphLayout,
): FlowCard[] {
  const byId = new Map(cards.map((card) => [card.stage.id, card]));
  return layout.nodes.flatMap(({ id }) => byId.get(id) ?? []);
}
