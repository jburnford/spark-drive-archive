#!/usr/bin/env bash
# Rebuild every published artifact in dependency order, then write the manifest and verify the result.
# Needs: python with duckdb + rdflib, the raw sources under human_trade/raw_sources/, and the external data
# roots (override with OE_WD_SLIM_GLOB, OE_OCR_ROOT, OE_GUTENBERG_ROOT, OE_CUST4_ROOT, OE_TTJ_ROOT, OE_CLIWOC_ROOT). Outputs are deterministic.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-python3}"
"$PY" human_trade/scripts/build_human_layer1.py          # raw transcriptions -> observations
"$PY" human_trade/scripts/ground_places_v2.py            # places and polities
"$PY" scripts/parse_commercial_dictionaries.py           # six dictionaries -> lexicon
"$PY" scripts/ground_dictionary_binomials.py             # Linnaean names -> taxa
"$PY" human_trade/scripts/build_skos_v4.py               # customs vocabulary (+ curated tables)
"$PY" scripts/build_commodity_gazetteer.py               # document-attested tier, gazetteer, extended vocabulary
"$PY" scripts/build_cust4_layer.py                       # Layer 2: CUST 4 ledgers (needs OE_CUST4_ROOT)
"$PY" scripts/compare_cust4_national_totals.py           # CUST 4: each year against the published total of imports
"$PY" scripts/check_cust4_official_rates.py             # CUST 4: lines before 1856 to look at again (no figure is changed)
"$PY" scripts/check_cust4_country_totals.py            # CUST 4: each country against the total written under it
"$PY" scripts/build_port_gazetteer.py                    # ports of the timber lists and CLIWOC logbooks (needs OE_TTJ_ROOT, OE_CLIWOC_ROOT)
"$PY" scripts/flag_inland_ports.py                       # coast, lake, river or neither for each port (needs OE_NATURAL_EARTH_ROOT)
"$PY" scripts/export_linked_places.py                    # port gazetteer in Linked Places format (for the World Historical Gazetteer)
"$PY" scripts/build_ttj_layer.py                         # Layer 2: Timber Trades Journal shipments (needs OE_TTJ_ROOT)
"$PY" scripts/build_archive_layer.py                     # Layer 2: archive page mentions (needs OE_ARCHIVE_ROOT; private input, counts only)
"$PY" scripts/build_urquhart_trade_layer.py              # Layer 2: Urquhart (1910) import and export lists of each port
"$PY" scripts/build_ta_fertiliser_layer.py               # Layer 2: Tropical Agriculturist fertilisers, joined to Ceylon Blue Book imports (needs OE_TA_ROOT, OE_CEYLON_SPINE)
"$PY" scripts/link_cust4_urquhart_ports.py               # CUST 4 (1899) flows and the ports Urquhart says export the same goods
"$PY" scripts/unpack_unenumerated_from_books.py          # catalogue of unenumerated commodities
"$PY" scripts/build_end_use_network.py                   # end-use network and evidence records
# docs/industries/ is built by hand after a change to the industry ontology (it reads build/graph from scripts/build_graph.py):
#   python3 industry_ontology/build_v5.py && python3 scripts/build_graph.py && python3 industry_ontology/build_industry_view.py --public
"$PY" human_trade/scripts/build_skos_html_inspector.py   # HTML inspector and docs/index.html
"$PY" scripts/build_entity_pages.py
"$PY" scripts/build_manifest.py
"$PY" scripts/verify.py
