import { Link, VStack } from "@chakra-ui/react";

import EntityCard from "../../../../components/data-display/EntityCard";
import { useLocale } from "../../../../contexts/LocaleContext";
import { formatDate } from "../../../../utils/format/formatDate";
import type { DocumentScreenshot, DocumentSource } from "../../types";

export interface DocumentEvidenceProps {
  sources: DocumentSource[];
  screenshots: DocumentScreenshot[];
}

/** The source excerpts, then one link per screenshot with the date it was fetched. */
export default function DocumentEvidence({
  sources,
  screenshots,
}: DocumentEvidenceProps) {
  const { t, locale } = useLocale();

  return (
    <VStack align="stretch" gap={3}>
      {sources.map((source, index) => (
        <EntityCard
          key={`${source.procedure_title}-${index}`}
          title={source.procedure_title}
          description={source.excerpt}
        />
      ))}
      {screenshots.map((shot) => (
        <Link
          key={shot.url}
          href={shot.url}
          target="_blank"
          rel="noreferrer"
          color="text.link"
        >
          {t("candidates.screenshot_fetched", {
            time: formatDate(shot.fetched_at, locale),
          })}
        </Link>
      ))}
    </VStack>
  );
}
