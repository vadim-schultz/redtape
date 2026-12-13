import { Badge, Text, Wrap } from "@chakra-ui/react";

import { useLocale } from "../../../../contexts/LocaleContext";

/** One other name of a document and the locale that the name is written in. */
export interface DocumentAlias {
  text: string;
  text_locale: string;
}

export interface AliasChipsProps {
  /** The document title; an alias equal to it is not shown. */
  title: string;
  aliases: readonly DocumentAlias[];
}

/** The aliases that differ from the title, in their order. */
function visibleAliases(
  title: string,
  aliases: readonly DocumentAlias[],
): DocumentAlias[] {
  return aliases.filter((alias) => alias.text !== title);
}

/** The other names of a document as chips under an "Also called" label; renders nothing when no name differs from the title. */
export default function AliasChips({ title, aliases }: AliasChipsProps) {
  const { t } = useLocale();
  const names = visibleAliases(title, aliases);

  if (names.length === 0) return null;

  return (
    <Wrap gap={2} align="center">
      <Text fontSize="sm" color="fg.muted">
        {t("documents.also_called")}
      </Text>
      {names.map((alias) => (
        <Badge
          key={`${alias.text_locale}:${alias.text}`}
          lang={alias.text_locale}
          size="sm"
          variant="subtle"
        >
          {alias.text}
        </Badge>
      ))}
    </Wrap>
  );
}
