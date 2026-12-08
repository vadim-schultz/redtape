/** The list source this build reads: the resolved document cards only when `VITE_DOCUMENTS_SOURCE` says so. */
export const documentsSource =
  import.meta.env.VITE_DOCUMENTS_SOURCE === "resolved"
    ? "resolved"
    : "candidates";

/** The item page that a document card links to for the active source. */
export function documentDetailPath(id: string): string {
  return documentsSource === "resolved"
    ? `/documents/${id}`
    : `/candidates/${id}`;
}
