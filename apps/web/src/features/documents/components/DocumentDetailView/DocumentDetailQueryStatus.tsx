import { LuFileX } from "react-icons/lu";

import AppCard from "../../../../components/data-display/AppCard";
import EmptyStateCard from "../../../../components/feedback/EmptyStateCard";
import QueryError from "../../../../components/feedback/QueryError";
import type { QueryStatus } from "../../../../components/feedback/queryStatus";
import { useLocale } from "../../../../contexts/LocaleContext";
import { isNotFound } from "../../../../services/apiErrors";

import DocumentDetailContent from "./DocumentDetailContent";
import DocumentDetailSkeleton from "./DocumentDetailSkeleton";
import type { DocumentDetailViewModel } from "./documentDetailViewModel";

export interface DocumentDetailQueryStatusProps {
  status: QueryStatus;
  /** Undefined while the detail is not loaded; the not-found state then shows. */
  viewModel: DocumentDetailViewModel | undefined;
}

function DocumentNotFound() {
  const { t } = useLocale();

  return (
    <AppCard>
      <EmptyStateCard
        icon={LuFileX}
        content={{ title: t("documents.not_found") }}
      />
    </AppCard>
  );
}

function renderQueryStatus({
  status,
  viewModel,
}: DocumentDetailQueryStatusProps) {
  if (status.isLoading) return <DocumentDetailSkeleton />;
  if (status.isError && !isNotFound(status.error)) {
    return (
      <AppCard>
        <QueryError onRetry={status.onRetry} />
      </AppCard>
    );
  }
  if (!viewModel) return <DocumentNotFound />;

  return <DocumentDetailContent viewModel={viewModel} />;
}

export default function DocumentDetailQueryStatus(
  props: DocumentDetailQueryStatusProps,
) {
  return renderQueryStatus(props);
}
