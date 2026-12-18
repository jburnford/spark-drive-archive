#!/usr/bin/env bash
# Rebuild the London OS-works linking and the industry map, in order.
#   bash scripts/london_os_works/run_all.sh [version] [--streets]
# --streets also rebuilds the street layer first (several minutes). Inputs outside the
# repository are under $OE_SOURCES (see paths.py).
set -euo pipefail
cd "$(dirname "$0")"
VER=${1:-latest}
OE=${OE_SOURCES:-/home/jic823/oe_sources}
D=$OE/london_directories
L=../../industry_sites/london
if [[ " $* " == *" --streets "* ]]; then
  # caches: label_groups.parquet, osm_named_ways.parquet (delete to rebuild)
  python3 ../build_london_street_layer.py \
    --text /home/jic823/book_website/reference/epfl-london-os-text/londonos_texts_postcorrected.gpkg \
    --osm $OE/osm_greater_london/greater-london-latest.osm.pbf \
    --po $D/parsed/po_london_1895_street.tsv \
    --kelly $D/parsed_kelly_draft/kellys_suburban_north_1896_p1.tsv \
    --out-dir $OE/london_streets
fi
# directory sites vs OS works (strict/loose tiers)
python3 ../compare_directory_industry.py --streets $OE/london_streets \
  --po $D/parsed/po_london_1895_street.tsv --kelly $D/parsed_kelly_draft/kellys_suburban_north_1896_p1.tsv \
  --trades $L/curated_directory_trades.tsv --works $L/london_industry_sites.geojson
python3 resolve_unplaced.py                   # OS works with no placed entry: directory text by locality
python3 os_maptext_match.py                   # firm names written on the OS sheet
python3 neighbour_ground.py                   # directory neighbours of the works
python3 po_firm_table.py                      # firms' works addresses from the commercial and trades sections
python3 office_works.py                       # City and W.C. offices -> works of the same firm
python3 export_industry_map.py "$VER"         # first pass: works and firm links
python3 bho_match.py                          # BHO and Crory histories against linked works
python3 export_industry_map.py "$VER"         # second pass: adds the histories
python3 export_extractions.py                 # CC0 extractions (and ODbL geometry) into the repository
