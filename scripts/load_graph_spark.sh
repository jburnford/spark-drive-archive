#!/usr/bin/env bash
# Rebuild the Global Ghost Acres working graph on spark from the CSVs of scripts/build_graph.py.
#
#   python3 scripts/build_graph.py            # writes build/graph/*.csv
#   bash scripts/load_graph_spark.sh          # copies them to spark, imports, restarts the database
#
# The database is thrown away and rebuilt each time (neo4j-admin full import); nothing in it is edited by hand.
# Container neo4j-ghost-acres (neo4j:5-community), on spark only:
#   browser  http://127.0.0.1:7479   bolt  bolt://127.0.0.1:7692   (ssh -L 7479:127.0.0.1:7479 -L 7692:127.0.0.1:7692 spark)
#   user neo4j; the password is in ~/.config/ghost-acres/neo4j.env on spark (NEO4J_PASSWORD=...), made on first run.
# Query from anywhere with ssh:
#   ssh spark 'source ~/.config/ghost-acres/neo4j.env; docker exec -i neo4j-ghost-acres cypher-shell -u neo4j -p "$NEO4J_PASSWORD"' <<< 'MATCH (n) RETURN labels(n)[0], count(*);'
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
SRC=${1:-$HERE/build/graph}
BASE=/mnt/data/jic823/neo4j_ghost_acres
NAME=neo4j-ghost-acres
IMAGE=neo4j:5-community

ls "$SRC"/commodity.csv >/dev/null
ssh spark "mkdir -p $BASE/data $BASE/import $BASE/logs ~/.config/ghost-acres && chmod 700 ~/.config/ghost-acres
  [ -f ~/.config/ghost-acres/neo4j.env ] || { umask 077; echo NEO4J_PASSWORD=\$(head -c 18 /dev/urandom | base64 | tr -d '/+=') > ~/.config/ghost-acres/neo4j.env; }"
rsync -a --delete "$SRC"/ spark:$BASE/import/

ssh spark bash -s <<EOF
set -euo pipefail
cd $BASE/import
docker rm -f $NAME >/dev/null 2>&1 || true
nodes=\$(for f in commodity substance industry place port source flow listing claim trade process material change mapindustry works firm ttjroute ttjcargo archivepages tamentions ceylonimport marketreport event lead graphmeta; do [ -e "\$f.csv" ] || continue; printf -- ' --nodes=/import/%s.csv' \$f; done)
rels=\$(for f in rel_*.csv; do printf -- ' --relationships=/import/%s' \$f; done)
docker run --rm --user \$(id -u):\$(id -g) -v $BASE/data:/data -v $BASE/import:/import -v $BASE/logs:/logs $IMAGE \
  neo4j-admin database import full neo4j --overwrite-destination=true --multiline-fields=true \
  --ignore-empty-strings=true --skip-bad-relationships=true --bad-tolerance=100000 \
  --report-file=/logs/import.report \$nodes \$rels > $BASE/logs/import.out 2>&1 || true
if ! grep -q 'IMPORT DONE' $BASE/logs/import.out; then
  grep -E 'Caused by|IMPORT FAILED|Error' $BASE/logs/import.out | head -5; echo "import failed: see $BASE/logs/import.out" >&2; exit 1
fi
grep -E 'IMPORT DONE|Imported:|  [0-9,.]+ (nodes|relationships|properties)' $BASE/logs/import.out
echo "bad relationships skipped: \$(wc -l < $BASE/logs/import.report 2>/dev/null || echo 0)"
source ~/.config/ghost-acres/neo4j.env
docker run -d --name $NAME --restart unless-stopped --user \$(id -u):\$(id -g) \
  -p 127.0.0.1:7479:7474 -p 127.0.0.1:7692:7687 \
  -v $BASE/data:/data -v $BASE/logs:/logs \
  -e NEO4J_AUTH=neo4j/\$NEO4J_PASSWORD -e NEO4J_server_memory_heap_max__size=8G \
  -e NEO4J_server_memory_pagecache_size=4G $IMAGE >/dev/null
for i in \$(seq 60); do docker exec $NAME cypher-shell -u neo4j -p "\$NEO4J_PASSWORD" 'RETURN 1' >/dev/null 2>&1 && break; sleep 2; done
docker exec -i $NAME cypher-shell -u neo4j -p "\$NEO4J_PASSWORD" <<'CYPHER'
CREATE CONSTRAINT commodity_id IF NOT EXISTS FOR (n:Commodity) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT place_id IF NOT EXISTS FOR (n:Place) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT port_id IF NOT EXISTS FOR (n:Port) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT industry_id IF NOT EXISTS FOR (n:Industry) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT substance_id IF NOT EXISTS FOR (n:Substance) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT source_id IF NOT EXISTS FOR (n:Source) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT trade_id IF NOT EXISTS FOR (n:Trade) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT process_id IF NOT EXISTS FOR (n:Process) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT material_id IF NOT EXISTS FOR (n:Material) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT works_id IF NOT EXISTS FOR (n:Works) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT firm_id IF NOT EXISTS FOR (n:Firm) REQUIRE n.id IS UNIQUE;
CREATE CONSTRAINT mapindustry_id IF NOT EXISTS FOR (n:MapIndustry) REQUIRE n.id IS UNIQUE;
CREATE INDEX works_name IF NOT EXISTS FOR (n:Works) ON (n.name);
CREATE INDEX ttjroute_year IF NOT EXISTS FOR (n:TtjRoute) ON (n.year);
CREATE INDEX ttjcargo_year IF NOT EXISTS FOR (n:TtjCargo) ON (n.year);
CREATE INDEX flow_year IF NOT EXISTS FOR (n:Flow) ON (n.year);
CREATE INDEX listing_edition IF NOT EXISTS FOR (n:Listing) ON (n.edition);
CREATE INDEX marketreport_year IF NOT EXISTS FOR (n:MarketReport) ON (n.year);
CREATE INDEX claim_type IF NOT EXISTS FOR (n:Claim) ON (n.claim_type);
CREATE INDEX claim_year IF NOT EXISTS FOR (n:Claim) ON (n.year_printed);
CREATE INDEX commodity_label IF NOT EXISTS FOR (n:Commodity) ON (n.label);
CALL db.awaitIndexes(300);
MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label;
CYPHER
EOF
