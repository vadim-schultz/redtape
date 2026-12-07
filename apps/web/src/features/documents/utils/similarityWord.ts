import { type BandCutoff, bandAt, clampUnit } from "./bandLookup";

/** Word that describes how closely a document matches the query. */
export type SimilarityWord = "weak" | "fair" | "strong";

/** Upper limit of each word below the top one, weakest first. */
const SIMILARITY_CUTOFFS: readonly BandCutoff<SimilarityWord>[] = [
  [0.4, "weak"],
  [0.7, "fair"],
];

/** The word for a similarity; null means no similarity was measured, so no word. */
export function similarityWord(
  similarity: number | null,
): SimilarityWord | null {
  if (similarity === null) return null;
  return bandAt(clampUnit(similarity), SIMILARITY_CUTOFFS, "strong");
}
