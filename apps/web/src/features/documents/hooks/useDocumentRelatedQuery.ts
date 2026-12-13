import { queryKeys } from "../../../app/queryKeys";
import { useLocale } from "../../../contexts/LocaleContext";
import { useApiQuery } from "../../../hooks/useApiQuery";
import type { DocumentRelatedResponse } from "../types";
import { fetchDocumentRelated } from "../services/documentsApi";
import { documentDetailAvailable } from "../services/documentSource";

/** The group siblings of a document; idle outside the resolved source, so candidates mode sends no request. */
export function useDocumentRelatedQuery(id?: string) {
  const { locale } = useLocale();

  return useApiQuery<DocumentRelatedResponse>(
    [...queryKeys.documents.detail(id, locale), "related"],
    () => fetchDocumentRelated({ locale, id: id as string }),
    { enabled: !!id && documentDetailAvailable },
  );
}
