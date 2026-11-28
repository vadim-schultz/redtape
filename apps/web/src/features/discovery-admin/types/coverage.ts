export type DiscoveryTaskCounts = {
  total: number;
  pending: number;
  claimed: number;
  completed: number;
  failed: number;
};

export type DiscoveryRun = {
  id: string;
  kind: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  claimed_count: number;
  completed_count: number;
  failed_count: number;
  skipped_count: number;
  remaining_count: number | null;
  stop_reason: string | null;
  error_detail: string | null;
};

/** Artifact count and stored bytes of one kind. */
export type DiscoveryArtifactTotals = { count: number; bytes: number };

/** Stored artifacts per kind against the storage cap the API reports. */
export type DiscoveryArtifactCoverage = {
  /** Keyed by artifact kind; a kind this client does not know yet still counts. */
  by_kind: Record<string, DiscoveryArtifactTotals>;
  total_bytes: number;
  bytes_cap: number;
};

/** Completed `llm_extract` tasks by what the model run produced. */
export type DiscoveryLlmOutcomes = {
  extracted: number;
  no_documents: number;
  login_wall: number;
  no_content: number;
};
