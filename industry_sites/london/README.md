# London industrial sites, c.1865–75 and c.1893–95

The works that the Ordnance Survey's large-scale London maps label, digitised as footprints in two editions: the first series (1860s–70s) and the 1890s revision. These layers began as the swipe-map project (`/home/jic823/swipe_map`), whose goal was an interactive map that follows the commodity chains back from London's major industries, and in some cases from single factories. This directory links those works to the Open Empire vocabulary so that the map can do that.

## Source (`source/`)

Copied unchanged from the swipe-map project on 2026-12-12:

| File | What it is | SHA-256 |
|---|---|---|
| `Industry1865-75.zip` | Original shapefile, British National Grid, 888 works | `d45046852db9f2662de730de104a4bdd39bd0e82cb906393294e5b3df3433d74` |
| `Industry1893-95.zip` | Original shapefile, British National Grid, 1,131 works | `73a61a6d0d9d8167f8087d676f90c0460f85bf7ca5d95e7307fa7b3da0fa86ac` |
| `Industry_1865-75.geojson` | The same, reprojected to WGS 84 by `convert_data.py` | `18ed37b82a3654056ce23c94e38586dabc7a224084930f07ca08f2ca7863e729` |
| `Industry_1893-95.geojson` | The same, reprojected to WGS 84 by `convert_data.py` | `ab44155a15d0942674ae2838fed1cefb48131d325fff693236c548ff75614bd8` |
| `convert_data.py` | The swipe-map reprojection script (reads the unzipped shapefiles from `/tmp/swipe_unzip/`) | `7f94276719c06bcbd912fa8f307794209e1d024cfdf10f46d68bf4510fb735c3` |

Fields of the original layers: `Map_Name` (the label as printed on the map), `Type` (the coder's industry class, 31 values), `Products` (a product or material the coder added for about one record in six), `First_Date` / `Last_Date` (the coder's continuity marks: in the 1890s layer, 1860 means the works was already on the first map; in the 1860s layer, 1889 means gone by the revision), `QualityCon`, `Short_name`, `Web_refere` (Survey of London, Grace's Guide and Wikipedia pages for a few works). `Full_name` and `Web_Link` are empty.

**Rights and credit.** The layers are the project lead's own data (Jim Clifford; the shapefiles are dated December 2019), confirmed on 2026-12-12, and are published with the rest of the repository under CC0. The underlying Ordnance Survey maps of the 1860s–90s are out of copyright.

## What is built

`python scripts/build_london_industry_sites.py` writes:

- `london_industry_records.tsv`: one row per works as one edition labels it (`os1865_0001`, `os1893_0001`, … in source order), with its point, area, site and links.
- `london_industry_sites.tsv`: one row per plot. Works whose footprints overlap by at least half of the smaller footprint across the two editions are one site (`ldn_site_*`). `continuity` says whether the plot holds the same works (same name), the same industry under a new name, a changed use, or appears in one edition only. `coder_reading` gives the original coder's continuity mark for comparison.
- `london_industry_links.tsv`: links from each record to industries of the end-use scheme (`oe:ind_*`) and to commodity concepts or substance groups (`htc:*`). Each link records its basis (`map_label`, `products_field` or `map_type`), the words that matched, and the curated term.
- `london_industry_review_queue.tsv`: labels with no link from their own words, and commodity-gazetteer hits in labels that no curated term uses (leads, not links).
- `london_industry_sites.geojson`: the records with site and links, for the map.
- `LONDON_INDUSTRY_REPORT.md`: the counts, the industries the scheme lacks, and the review items.

## Rules

1. **Links come from the map's own words.** A works is linked to a commodity only where its label (or the coder's Products field) names it. `made` and `worked` follow the word: a *Glue Works* made glue, a *Rice Mill* worked rice; `made_or_worked` where the word allows both (*Lead Works*). Nothing is added from outside knowledge of the firm.
2. **The label decides the industry; the Type class fills in.** Where the label names a process (*Brewery*, *Tannery*, *Soap Works*), that sets the industry. Where the label is generic (*Grove Works*), the coder's Type class gives it, marked `basis = map_type` with the crosswalk's relation (`exact`, `narrower`, `broader`, `one_of`, `related`).
3. **One plot, two maps.** The site is the entity; each edition's works on it is a record. A changed use on a plot (a starch works become an oil works) is kept as a finding, not merged away.
4. **Industry inputs are a separate reading.** The end-use network says what an industry used, from the commercial dictionaries. It is not evidence about any one factory. The map may join the two, but must label the join as industry-level. Firm-level inputs need the business records.

## Next steps

- Decide on the industries the scheme lacks (see the report). The largest are chemical manufacture, sawmilling, engineering, flour and rice milling, food preserving, gas making and cooperage. Each new industry needs dictionary evidence for its inputs, as the existing 18 have.
- Work the review queue: generic labels (*Chemical Works*, *Oil Works*) and terms not yet curated.
- Ground named firms (Price's Patent Candle, Tate, Lyle, Brunner Mond, Yarrow) to Wikidata, as the start of the firm layer that the business records will extend.
