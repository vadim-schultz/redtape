# Source survey

Written for: the project owner and the engineers who plan source crawls.

This survey records which further public sources may be read automatically. For each source it gives the `robots.txt`
rule, the terms, the licence and format, what the source adds to a page, and a verdict. No source is crawled by this
survey. Chapter E3 of the regional coverage loop owns this file.

## Method

- Every page was read on 2027-01-01 with the user agent `Mozilla/5.0 (compatible; source-survey/1.0)`. The client name
  is generic. No name, address or project name was sent.
- Each request was one plain `GET` of a `robots.txt` file or of a terms, imprint or notes page. No other request was made.
- The survey made no request to `fimportal.de`, as the chapter requires.

## Verdicts

| Verdict | Meaning |
| --- | --- |
| `accept` | The terms name automated reading as allowed, and the page cites them. |
| `ask` | The terms allow reuse but do not mention automated reading, or the terms could not be read. The owner decides. |
| `reject` | The `robots.txt` rule or the terms forbid automated reading. |
| `open` | Not surveyed in this pass. |

## Sources

| Source | Host | `robots.txt` | Terms | Licence and format | Adds to a page | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| Federal statutes | `www.gesetze-im-internet.de` | `User-agent: *` with an empty `Disallow:`: all paths allowed | The notes page says the XML format is meant for automated processing, names a daily table of contents at `/gii-toc.xml`, and allows deep links. <https://www.gesetze-im-internet.de/hinweise.html> | Licence not read on the site. XML (DTD 1.01) and HTML. | Federal statute text for legal links. | `accept` |
| Bavarian law | `www.gesetze-bayern.de` | `User-agent: *` with `Allow: /` | The usage notes allow reproduction, distribution and further processing. They do not mention automated reading. <https://www.gesetze-bayern.de/Content/Document/Nutzungshinweise> | Licence not read. HTML. | Bavarian statute text for state-level legal links. | `ask` |
| FITKO documentation | `docs.fitko.de` | `User-agent: *` with `Allow: /`, and sitemaps for each documentation area, including `fim`, `pvog` and `xzufi` | The home page names CC BY 4.0, CC BY-SA 3.0 and EUPL-1.2. The page does not map each licence to content, and the terms text was not read. <https://docs.fitko.de/> | HTML | Reference text for the FIM and XZuFi standards. It is not FIM data. | `ask` |
| XRepository (KoSIT) | `www.xrepository.de` | No robots file. `/robots.txt` returns the HTML start page. | `/impressum` and `/nutzungsbedingungen` return the same page shell with no text, so the terms cannot be read over plain HTTP. | Not read. Code lists and XÖV standards. | Code lists that the standards use. | `ask` |
| FIM portal | `fimportal.de` | Not requested. The chapter records that its `robots.txt` blocks AI crawlers. This survey did not re-read it. | Not read. | Not read. | FIM service descriptions. | `reject` |
| GovData web | `www.govdata.de` | `User-agent: *` with `Disallow: /` | The usage notes forbid load that burdens the platform beyond reason. <https://www.govdata.de/nutzungshinweise> | Site text under CC BY 3.0 DE, as the usage notes state. Dataset licences are separate. | Open-data catalogue pages. | `reject` |
| GovData CKAN API | `ckan.govdata.de` | `User-agent: *` with `Disallow: /` | Not read. The `robots.txt` rule covers every path. | Not read. JSON. | Catalogue metadata for the `govdata` source, which the current catalogue ingest reads. | `reject`, see finding 1 |
| Municipal statutes | Many hosts | Not surveyed | Not surveyed | Not surveyed | Municipal ordinances. | `open` |
| Sector registers | Many hosts | Not surveyed. The `robots.txt` of `www.handelsregister.de` returns 404, which is not a rule. | Not surveyed | Not surveyed | Sector register entries. | `open` |

## Findings for the owner

1. **The CKAN API host disallows every path.** `ckan.govdata.de/robots.txt` reads `User-agent: *` and `Disallow: /`.
   The `govdata` catalogue ingest (chapter 12, see [government-data-sources.md](government-data-sources.md)) reads the
   CKAN Action API on that host. This survey changes nothing in the ingest. The owner decides whether that use continues.
2. **Two groups are not surveyed.** Municipal statutes have no single host, so they need a named list of hosts first.
   Sector registers need the same. Neither has a verdict.

## Proposed chapters

Only accepted sources get a proposed chapter. No chapter is written here.

- **Federal statute links.** Read the daily table of contents at `gesetze-im-internet.de/gii-toc.xml`, and link
  requirements to the federal statutes that they cite. The chapter would touch `apps/discovery-ingest/` only. It does not
  read the CKAN host, so finding 1 does not block it.
