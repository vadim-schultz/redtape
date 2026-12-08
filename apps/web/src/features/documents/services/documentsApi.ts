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

/** One page from the candidate list, shown as documents. */
async function fetchCandidatePage({
  locale,
  request,
}: ListParams): Promise<DocumentListResponse> {
  const page = await apiRequest<CandidateListResponse>("/api/v1/candidates", {
    method: "GET",
    locale,
    query: listQuery(request),
  });
  return toDocumentListResponse(page);
}

/** One page of resolved document cards. */
async function fetchCardPage({
  locale,
  request,
}: ListParams): Promise<DocumentListResponse> {
  const page = await apiRequest<DocumentCardListResponse>("/api/v1/documents", {
    method: "GET",
    locale,
    query: listQuery(request),
  });
  return toDocumentCardListResponse(page);
}

/** One page of documents, from the list source that the build selects. */
export async function fetchDocuments(
  params: ListParams,
): Promise<DocumentListResponse> {
  if (documentsSource === "resolved") {
    return fetchCardPage(params);
  }
  return fetchCandidatePage(params);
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
