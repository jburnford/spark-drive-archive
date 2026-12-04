# Port gazetteer

Ports named in the two port-level sources Open Empire draws on, each with a point and, where one fits, a link
to Wikidata. Built by `scripts/build_port_gazetteer.py`.

| Source | Period | What it gives |
|---|---|---|
| *Timber Trades Journal* import lists ([timber-data](https://github.com/jburnford/timber-data)) | 1874–1900 | Ports of loading and British and Irish ports of arrival, geocoded in that project. |
| CLIWOC ship logbooks ([CLIWOC_work](https://github.com/jburnford/CLIWOC_work)) | 1750–1850 | Ports, anchorages, islands and coasts named in Dutch, British, Spanish and French logbooks. Names with at least 20 mentions are taken. |
| [Enslaved.org](https://enslaved.org) linked open data (Enslaved: Peoples of the Historical Slave Trade, Michigan State University, Matrix) | 1590s–1860s | Places it types as ports, with the number and the first and last year of the voyages, embarkations and disembarkations recorded there. Only places and counts are taken; nothing about any person. |
| Canadian trade tables (this project's hand-transcribed data) | 1763–1883 | The customs ports of Ontario and Quebec named in the Canadian export and trade tables, with the years they appear and the Wikidata link already made for that data. They are ports of entry, so some are lake, river or border posts and not sea harbours. |

The logbooks are a record of where ships went, chiefly naval and East India Company ships. They are used here
as dated evidence that a port was in use, not as a record of trade and not as a source of coordinates. For each
port the gazetteer gives the first and last year a logbook names it as the start or end of a voyage
(`cliwoc_first_year`, `cliwoc_last_year`), the number of years it is named (`cliwoc_years_attested`) and the
flags of the ships (`cliwoc_flags`). A year here proves the port was in use that year. The absence of a year
proves nothing: the logbooks are a sample, thin before 1750, and London itself is first named only in 1764.

The logbooks' positions come from ships at sea or at anchor and can be far from the port (Rotterdam's falls in
the English Channel). They are never published as a port's point. A logbook port has a point only when it is
linked to a Wikidata entry, and then the point is that entry's. The logbook position is used for one thing:
telling apart places of the same name when choosing the entry.

Enslaved.org's points are deliberate geocodes of each port, so they are used like the timber project's: to
choose the Wikidata entry (same name, within 40 km) and, where no entry is linked, as the port's point. Where
Enslaved.org and another source use one name for places more than 500 km apart (Port Louis, St Thomas, Newport),
the two are kept as separate ports. `enslaved_org_ports.tsv` is the extract the gazetteer reads, made by
`scripts/extract_enslaved_ports.py` from the project's Wikibase dump.

## Files

| File | Contents |
|---|---|
| `port_gazetteer.tsv` | One row per port: identifier, name, point and its source, Wikidata entry, how it was linked, the names as recorded. |
| `curated_port_links.tsv` | Hand-curated links, applied before the rules: a chosen entry, or `none` to refuse a link. |
| `port_review_queue.tsv` | Ports with no link, largest first, with entries of the same name. |
| `PORT_GAZETTEER_REPORT.md` | Counts. Regenerated each build. |

## How a port is linked

Identifiers and labels come only from the local Wikidata snapshot, never from memory. `link_basis` says which
rule applied:

- `name_and_within_40_km` / `name_and_within_300_km`: the port's name equals the entry's English label or an
  alias, and the entry lies within that distance of the source's point (40 km for timber ports, 300 km for the
  rougher logbook points). Of several, the entry with most sitelinks.
- `settlement_at_the_point`: a timber port whose name matches nothing (period spellings such as Christiania or
  Sundswall) takes the settlement with most sitelinks within 3 km of its point. This is a weaker basis: it
  says what stands at the point today, and should be read as such.
- `curated`: a row of `curated_port_links.tsv`, drafted with Claude from snapshot lookups and not yet reviewed
  by hand.

A port is never linked by name alone. A trial of that rule put "Havre" in Montana.
