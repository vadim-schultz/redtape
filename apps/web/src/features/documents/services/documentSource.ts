/** The list sources the web can read: the candidate list (default) or the resolved document cards. */
export const DOCUMENTS_SOURCES = ["candidates", "resolved"] as const;

export type DocumentsSource = (typeof DOCUMENTS_SOURCES)[number];

function isDocumentsSource(value: string): value is DocumentsSource {
  return DOCUMENTS_SOURCES.some((source) => source === value);
}

/** Parse `VITE_DOCUMENTS_SOURCE`: unset or empty means `candidates`, and any other unknown value throws. */
export function parseDocumentsSource(raw: string | undefined): DocumentsSource {
  if (raw === undefined || raw === "") {
    return "candidates";
  }
  if (isDocumentsSource(raw)) {
    return raw;
  }
  throw new Error(
    `VITE_DOCUMENTS_SOURCE must be one of ${DOCUMENTS_SOURCES.join(", ")}; got "${raw}"`,
  );
}

/** The list source this build reads, parsed once when the module loads so a bad value fails at config parse. */
export const documentsSource: DocumentsSource = parseDocumentsSource(
  import.meta.env.VITE_DOCUMENTS_SOURCE,
);

/** Whether the item page can read its document, which only the resolved source serves. */
export const documentDetailAvailable = documentsSource === "resolved";

/** Whether a card's id is a candidate id, so the candidate translation route can serve it. */
export const cardIdsAreCandidates = documentsSource === "candidates";

/** The item page that a document card links to for the active source. */
export function documentDetailPath(id: string): string {
  return documentsSource === "resolved"
    ? `/documents/${id}`
    : `/candidates/${id}`;
}
