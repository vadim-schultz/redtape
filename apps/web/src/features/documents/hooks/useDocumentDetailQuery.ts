import { queryKeys } from "../../../app/queryKeys";
import { useLocale } from "../../../contexts/LocaleContext";
import { useApiQuery } from "../../../hooks/useApiQuery";
import { fetchDocumentDetail } from "../services/documentsApi";
import { documentDetailAvailable } from "../services/documentSource";
import type { DocumentDetail } from "../types";

/** The document detail; idle outside the resolved source, so candidates mode sends no request. */
export function useDocumentDetailQuery(id?: string) {
  const { locale } = useLocale();

  return useApiQuery<DocumentDetail>(
    queryKeys.documents.detail(id, locale),
    () => fetchDocumentDetail({ locale, id: id as string }),
    { enabled: !!id && documentDetailAvailable },
  );
}
