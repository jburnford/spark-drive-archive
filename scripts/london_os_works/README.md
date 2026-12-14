# London OS works: firm links and the industry map

Links each works on the OS London five-foot plan (editions c.1865–75 and 1893–95) to the firm
that ran it, its Grace's Guide page and its Wikidata items, and builds the self-contained map
page. Run everything in order with:

```bash
bash scripts/london_os_works/run_all.sh v17            # map version name
bash scripts/london_os_works/run_all.sh v17 --streets  # also rebuild the street layer first
```

Paths are set in `paths.py`. Code and curated tables are in the repository. Directory parses,
street layers, extracts and the built map are under `$OE_SOURCES` (default
`/home/jic823/oe_sources`). They stay outside because of their size or because the sources
carry rights the repository can't take on (see `SOURCES.md`).

| Step | Script | Writes (under `london_streets/`) |
|---|---|---|
| Street layer | `../build_london_street_layer.py` | `entries_placed.tsv`, street lines, junctions |
| Directory vs OS | `../compare_directory_industry.py` | `directory_industry_sites.tsv`, `os_works_vs_directory.tsv` |
| Unplaced works | `resolve_unplaced.py` | `os_first/unplaced_resolved.tsv` |
| Map text | `os_maptext_match.py` | `os_first/maptext_matches.tsv` |
| Neighbours | `neighbour_ground.py` | `os_first/neighbour_matches.tsv` |
| Map data and page | `export_industry_map.py [ver]` | `map/map_data.json`, `map/london_industry_1890s_map_<ver>.html` |
| Histories | `bho_match.py` | `os_first/bho_matches.tsv` (BHO and Crory rows against linked works) |

Two steps run twice. `bho_match.py` reads the firm links from `map_data.json`, so the exporter
runs once before it and once after it.

Helpers:
- `works_lists.py`: locate a works address on the street layer; also a CLI.
- `os_label_text.py`: read the OS label.
- `graces.py`: Grace's page-title guesses.
- `wd_keys.py`: name keys.

Not in the run:
- `bho_dir_match.py`: matching BHO firms through directory addresses. Parked because it was too noisy.
- `os_first_match.py`: the Silvertown pilot. Its inputs are in `os_first/pilot_silvertown/`.
- `check_map_popups.py [ver] [record_id]`: opens a popup in headless Chromium (needs playwright).

## Firm-link order

The exporter takes the first link it finds for each works, in this order:
1. curated: `curated_os_works_firms.tsv`;
2. firm named on the map;
3. named in a works list;
4. the directory names the works;
5. strict directory match;
6. directory neighbours;
7. loose match, labelled "loose" on the map.

Wikidata building and site items come from `curated_os_works_wikidata.tsv`.

## Wikidata extracts

Taken from the spark snapshot of 2026-11-09 (`/mnt/data/jic823/wikidata/20261109/slim/`) and
kept in `london_streets/wikidata/`:

| File | What it holds |
|---|---|
| `wd_london_coords.tsv` | items with coordinates in Greater London: qid, label, desc, p31, lat, lon, claims |
| `graces_ids.tsv` | Wikidata items that carry a Grace's Guide ID |
| `gg_items.tsv` | snapshot details for those items |
| `wd_in_works.tsv` | Wikidata items within 20 m of an OS works |
| `wd_in_works_kept.tsv` | the subset of `wd_in_works.tsv` kept for review |
