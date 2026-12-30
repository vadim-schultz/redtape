import { type ReactNode } from "react";

import {
  FlowGraph,
  type GraphLayout,
} from "../../../../components/data-display/FlowGraph";
import { useLocale } from "../../../../contexts/LocaleContext";
import { useNarrowScreen } from "../../hooks/useNarrowScreen";
import type { FlowStage } from "../../types";
import { orderedStages } from "../../utils/flowModel";
import FlowList from "./FlowList";
import FlowStageCard from "./FlowStageCard";
import type { FlowSelection } from "./flowSelection";

export interface FlowBoardProps {
  stages: FlowStage[];
  layout: GraphLayout;
  selection: FlowSelection;
}

/** The card of one stage id, selected when it is the chosen stage. */
function cardNode(
  stages: FlowStage[],
  selection: FlowSelection,
): (id: string) => ReactNode {
  const byId = new Map(stages.map((stage) => [stage.id, stage]));
  return (id) => {
    const stage = byId.get(id);
    if (!stage) return null;
    return (
      <FlowStageCard
        stage={stage}
        selected={selection.selectedId === id}
        onSelect={selection.onSelect}
      />
    );
  };
}

/** The stages as a graph on a wide screen and as a list below the md breakpoint. Both show the same cards. */
export default function FlowBoard({
  stages,
  layout,
  selection,
}: FlowBoardProps) {
  const { t } = useLocale();
  const narrow = useNarrowScreen();
  if (narrow) {
    return (
      <FlowList stages={orderedStages(stages, layout)} selection={selection} />
    );
  }

  return (
    <FlowGraph
      layout={layout}
      label={t("discovery_admin.flow.graph_label")}
      renderNode={cardNode(stages, selection)}
    />
  );
}
