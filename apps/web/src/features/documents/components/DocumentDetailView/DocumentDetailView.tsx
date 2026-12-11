import { Box, VStack } from "@chakra-ui/react";

import type { QueryStatus } from "../../../../components/feedback/queryStatus";

import DocumentBackButton from "./DocumentBackButton";
import DocumentDetailQueryStatus from "./DocumentDetailQueryStatus";
import type { DocumentDetailViewModel } from "./documentDetailViewModel";

export interface DocumentDetailViewProps {
  status: QueryStatus;
  viewModel: DocumentDetailViewModel | undefined;
  onBack: () => void;
}

export default function DocumentDetailView({
  status,
  viewModel,
  onBack,
}: DocumentDetailViewProps) {
  return (
    <Box>
      <VStack align="stretch" gap={4}>
        <DocumentBackButton onBack={onBack} />
        <DocumentDetailQueryStatus status={status} viewModel={viewModel} />
      </VStack>
    </Box>
  );
}
