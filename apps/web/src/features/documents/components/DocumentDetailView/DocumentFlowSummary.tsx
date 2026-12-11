import { Text } from "@chakra-ui/react";

import { useLocale } from "../../../../contexts/LocaleContext";

export interface DocumentFlowSummaryProps {
  ingress: number;
  egress: number;
}

/** One line counting the documents needed first and the documents that need this one. */
export default function DocumentFlowSummary({
  ingress,
  egress,
}: DocumentFlowSummaryProps) {
  const { t } = useLocale();

  return (
    <Text color="text.secondary">
      {t("candidates.flow_summary", { ingress, egress })}
    </Text>
  );
}
