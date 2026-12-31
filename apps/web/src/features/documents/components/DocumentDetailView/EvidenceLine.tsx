import { Badge, HStack, Link, Text, VStack } from "@chakra-ui/react";

import { useLocale } from "../../../../contexts/LocaleContext";
import type { ItemEvidence } from "../../types";
import { levelText } from "../../utils/levelName";

export interface EvidenceLineProps {
  evidence: ItemEvidence;
}

/** A link to an outside page, opened in a new tab. */
function OutboundLink({ href, label }: { href: string; label: string }) {
  return (
    <Link href={href} target="_blank" rel="noreferrer" color="text.link">
      {label}
    </Link>
  );
}

/** One piece of German evidence: its text, its condition, its level and its links. */
export default function EvidenceLine({ evidence }: EvidenceLineProps) {
  const { locale, t } = useLocale();
  const { translation } = evidence;

  return (
    <VStack align="stretch" gap={1}>
      <Text lang="de">{evidence.text}</Text>
      {translation ? <Text lang={locale}>{translation.text}</Text> : null}
      {evidence.condition ? (
        <Text fontSize="sm" color="fg.muted">
          {t("candidates.condition_label", { condition: evidence.condition })}
        </Text>
      ) : null}
      <HStack gap={3} wrap="wrap">
        <Badge size="sm" variant="subtle">
          {levelText(evidence.level, t("documents.level_federal"))}
        </Badge>
        {evidence.source_url ? (
          <OutboundLink
            href={evidence.source_url}
            label={t("documents.source_link")}
          />
        ) : null}
        {evidence.form_url ? (
          <OutboundLink href={evidence.form_url} label={t("documents.form")} />
        ) : null}
      </HStack>
    </VStack>
  );
}
