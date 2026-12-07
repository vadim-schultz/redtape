/** Word that describes how closely a document matches the query. */
export type SimilarityWord = "weak" | "fair" | "strong";

function clampUnit(similarity: number): number {
  if (!Number.isFinite(similarity)) return 0;
  return Math.min(1, Math.max(0, similarity));
}

/** The word for a similarity; null means no similarity was measured, so no word. */
export function similarityWord(
  similarity: number | null,
): SimilarityWord | null {
  if (similarity === null) return null;
  const value = clampUnit(similarity);
  if (value < 0.4) return "weak";
  if (value < 0.7) return "fair";
  return "strong";
}
