import type { CatalogueSummaryChips } from "./catalogue";
import type {
  DiscoveryArtifactCoverage,
  DiscoveryLlmOutcomes,
  DiscoveryRun,
  DiscoveryTaskCounts,
} from "./coverage";
import type { TranslationLocaleCoverage } from "./translationCoverage";
import type {
  DiscoverySource,
  DiscoveryTaskKind,
  FlowResource,
  FlowRunStatus,
  FlowStageState,
} from "./values";

/** The newest run of a flow stage, as the flow route reports it. */
export type FlowLastRun = {
  status: FlowRunStatus;
  stop_reason: string | null;
  started_at: string;
  finished_at: string | null;
};

/** One failed task of a stage: its kind, its catalogue source, its target and its last attempt. */
export type FlowFailure = {
  id: string;
  kind: DiscoveryTaskKind;
  source: DiscoverySource;
  target_url: string;
  attempt_count: number;
  result_note: string | null;
  updated_at: string;
};

/** One stage of the flow: its state, ready work, failures in 24 h, last run, task counts and newest failures. */
export type FlowStage = {
  id: string;
  label: string;
  state: FlowStageState;
  ready: number;
  failed_24h: number;
  last_run: FlowLastRun | null;
  tasks: DiscoveryTaskCounts | null;
  recent_failures: FlowFailure[];
};

/** How a stage feeds the next. `manual_only` marks a feed that only an operator command makes. */
export type FlowEdge = {
  from: string;
  to: string;
  tasks_created_24h: number;
  manual_only: boolean;
};

/** One free-tier allotment: its period, whether the period is exhausted, its use, its cap and its spend in 24 h. */
export type FlowAllotment = {
  resource: FlowResource;
  period: string;
  exhausted: boolean;
  used: number;
  cap: number;
  spent_by_stage: Record<string, number>;
};

/** A stage with ready work that draws on an allotment with headroom left. */
export type FlowHeadroom = {
  resource: FlowResource;
  stage: string;
};

/** Candidate totals, plus the catalogue rows that are ready to emit. */
export type FlowCandidates = {
  total: number;
  staged: number;
  emitted: number;
  mentions: number;
  emit_ready: number;
};

/** Snapshot translation counts of one locale: translated, skipped, stale, pending and failed pages. */
export type FlowSnapshotCoverage = {
  translated: number;
  skipped: number;
  stale: number;
  pending: number;
  failed: number;
};

/** One locale of the flow's translation section: its card counts and its snapshot counts. */
export type FlowTranslationLocale = TranslationLocaleCoverage & {
  snapshot: FlowSnapshotCoverage;
};

/** Translation coverage in the flow: the candidates with a German card, the pages with a snapshot, and each locale. */
export type FlowTranslation = {
  denominator: number;
  snapshot_denominator: number;
  locales: FlowTranslationLocale[];
};

/** The admin pipeline flow (`GET /api/v1/discovery/admin/flow`). */
export type DiscoveryFlowResponse = {
  stages: FlowStage[];
  edges: FlowEdge[];
  allotments: FlowAllotment[];
  unused_headroom: FlowHeadroom[];
  catalogue: CatalogueSummaryChips;
  candidates: FlowCandidates;
  sources: Record<string, number>;
  tasks: DiscoveryTaskCounts;
  llm_outcomes: DiscoveryLlmOutcomes;
  artifacts: DiscoveryArtifactCoverage;
  fetch_attempts_total: number;
  stale_claims: number;
  stale_runs: number;
  failures_by_source: Record<string, number>;
  last_successful_run: DiscoveryRun | null;
  translation: FlowTranslation;
};
