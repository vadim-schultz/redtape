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

/** Shows the other names of a document as chips. Red stub: renders nothing until Green. */
export default function AliasChips(_props: AliasChipsProps) {
  return null;
}
