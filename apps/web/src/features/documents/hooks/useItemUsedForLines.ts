import { useInfiniteQuery } from "@tanstack/react-query";

import { queryKeys } from "../../../app/queryKeys";
import { useLocale } from "../../../contexts/LocaleContext";
import { fetchItemUsedFor } from "../services/documentsApi";
import type { ItemLine, ItemPage, UsedForPage } from "../types";

/** The most lines one used-for request asks for; the route's own maximum. */
const USED_FOR_WINDOW = 100;

export interface ItemUsedForLines {
  /** The lines of the page, then every window loaded so far. */
  lines: ItemLine[];
  /** True while some used-for lines are not loaded. */
  hasMore: boolean;
  /** True while a window is being fetched. */
  loading: boolean;
  /** Load the next window of lines. */
  loadMore: () => void;
}

/** The offset of the window after `last`, or undefined when no line is left to load. */
function nextWindowOffset(
  last: UsedForPage,
  _loaded: UsedForPage[],
  lastOffset: number,
): number | undefined {
  const next = lastOffset + last.lines.length;
  return last.lines.length > 0 && next < last.total ? next : undefined;
}

/** The used-for lines of an item: the lines of the page first, then each next window on request. */
export function useItemUsedForLines(
  documentId: string,
  page: ItemPage,
): ItemUsedForLines {
  const { locale } = useLocale();
  const query = useInfiniteQuery({
    queryKey: queryKeys.documents.usedFor(documentId, locale),
    queryFn: ({ pageParam }) =>
      fetchItemUsedFor({
        locale,
        id: documentId,
        offset: pageParam,
        limit: USED_FOR_WINDOW,
      }),
    initialPageParam: page.used_for.length,
    getNextPageParam: nextWindowOffset,
    enabled: false,
  });

  const loaded = query.data?.pages.flatMap((window) => window.lines) ?? [];
  const lines = [...page.used_for, ...loaded];

  return {
    lines,
    hasMore: lines.length < page.used_for_total,
    loading: query.isFetching,
    loadMore: () => {
      void query.fetchNextPage();
    },
  };
}
