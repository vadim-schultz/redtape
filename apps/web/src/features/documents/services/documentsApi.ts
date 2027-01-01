import { apiRequest } from "../../../services/api";
import { toListParams } from "../../../services/listQuery";
import type { CandidateListResponse } from "../../candidates/types";
import type {
  DocumentCardListResponse,
  DocumentDetail,
  DocumentListRequest,
  DocumentListResponse,
  DocumentRelatedResponse,
  UsedForPage,
} from "../types";
import {
  toDocumentAliases,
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

  const detail = await apiRequest<DocumentDetail>(`/api/v1/documents/${id}`, {
    locale,
    method: "GET",
  });
  return { ...detail, aliases: toDocumentAliases(detail.aliases) };
}

/** One window of the used-for lines of a registry item; the route serves at most 100 lines. */
export async function fetchItemUsedFor(params: {
  locale: string;
  id: string;
  offset: number;
  limit: number;
}): Promise<UsedForPage> {
  const { locale, id, offset, limit } = params;

  return apiRequest<UsedForPage>(`/api/v1/documents/${id}/used-for`, {
    locale,
    method: "GET",
    query: { offset, limit },
  });
}

/** How many related cards the page asks for; the API's own default is the same. */
const RELATED_LIMIT = 6;

/** The group siblings of one document, most similar first, at most ``RELATED_LIMIT`` cards. */
export async function fetchDocumentRelated(params: {
  locale: string;
  id: string;
}): Promise<DocumentRelatedResponse> {
  const { locale, id } = params;

  return apiRequest<DocumentRelatedResponse>(
    `/api/v1/documents/${id}/related`,
    {
      locale,
      method: "GET",
      query: { limit: RELATED_LIMIT },
    },
  );
}
