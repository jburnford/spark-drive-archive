#!/usr/bin/env bash
# Run Cypher against the Global Ghost Acres graph on spark. Query on stdin or as the first argument.
#   bash scripts/cypher.sh 'MATCH (i:Industry) RETURN i.label;'
#   bash scripts/cypher.sh < query.cypher
# Output is CSV-like (cypher-shell --format plain). Read-only use: the graph is rebuilt, never edited by hand.
set -euo pipefail
q=${1:-$(cat)}
printf '%s\n' "$q" | ssh spark 'source ~/.config/ghost-acres/neo4j.env; docker exec -i neo4j-ghost-acres cypher-shell -u neo4j -p "$NEO4J_PASSWORD" --format plain'
