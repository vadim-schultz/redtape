import { apiRequest } from "../../../services/api";
import { toListParams } from "../../../services/listQuery";
import type { CandidateListResponse } from "../../candidates/types";
import type {
  DocumentCardListResponse,
  DocumentDetail,
  DocumentListRequest,
  DocumentListResponse,
} from "../types";
import {
  toDocumentCardListResponse,
  toDocumentListResponse,
} from "./documentMapper";
import { documentsSource } from "./documentSource";

type ListParams = { locale: string; request: DocumentListRequest };

/** Selected codes as the API's CSV filter, or nothing when none. */
function codesFilter(codes: string[]): string | undefined {
  return codes.length > 0 ? codes.join(",") : undefined;
}

/** The search, page and category filter of one list request. */
function listQuery(request: DocumentListRequest) {
  const { categories, query } = request;
  return toListParams({
    ...query,
    filters: {
      category: codesFilter(categories),
    },
  });
}

/** One page from a list endpoint, mapped to documents. */
async function fetchListPage<TPage>(
  path: string,
  toPage: (page: TPage) => DocumentListResponse,
  { locale, request }: ListParams,
): Promise<DocumentListResponse> {
  const page = await apiRequest<TPage>(path, {
    method: "GET",
    locale,
    query: listQuery(request),
  });
  return toPage(page);
}

/** One page of documents, from the list source that the build selects. */
export async function fetchDocuments(
  params: ListParams,
): Promise<DocumentListResponse> {
  if (documentsSource === "resolved") {
    return fetchListPage<DocumentCardListResponse>(
      "/api/v1/documents",
      toDocumentCardListResponse,
      params,
    );
  }
  return fetchListPage<CandidateListResponse>(
    "/api/v1/candidates",
    toDocumentListResponse,
    params,
  );
}

export async function fetchDocumentDetail(params: {
  locale: string;
  id: string;
}): Promise<DocumentDetail> {
  const { locale, id } = params;

  return apiRequest<DocumentDetail>(`/api/v1/documents/${id}`, {
    locale,
    method: "GET",
  });
}
