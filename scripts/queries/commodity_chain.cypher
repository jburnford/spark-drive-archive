// Commodity chain: where an industry's inputs came from, across every layer of the graph.
//   bash scripts/cypher.sh < scripts/queries/commodity_chain.cypher
// Change the two parameters, then read the four result tables in turn.
// An input reaches the ledgers through its series: concepts that are the same goods, its narrower kinds, and the
// joint headings that include it ("Cutch and Gambier" for Cutch). Joint headings carry other goods too: say so.
:param industry => 'Calico Cloth & Calico Printing';
:param years => [1870, 1899];

// 1. Inputs and their series
MATCH (c:Commodity)-[u:USED_IN]->(:Industry {label: $industry})
MATCH (c)-[:SAME_GOODS_AS*0..3]-(x:Commodity)
OPTIONAL MATCH (x)-[:INCLUDES*0..3]->(down:Commodity)
OPTIONAL MATCH (up:Commodity)-[:INCLUDES]->(x)
WITH c, u, collect(DISTINCT down) + collect(DISTINCT up) AS series
RETURN c.id AS input_id, c.label AS input, u.role_label AS role, u.citation AS evidence,
       [s IN series WHERE s <> c | s.label] AS also_counts
ORDER BY role, input;

// 2. CUST 4: value by origin (place as it was) in each year
MATCH (c:Commodity)-[:USED_IN]->(:Industry {label: $industry})
MATCH (c)-[:SAME_GOODS_AS*0..3]-(x:Commodity)
OPTIONAL MATCH (x)-[:INCLUDES*0..3]->(down:Commodity)
OPTIONAL MATCH (up:Commodity)-[:INCLUDES]->(x)
WITH c, collect(DISTINCT down) + collect(DISTINCT up) AS series
UNWIND series AS s
MATCH (f:Flow)-[:OF]->(s) WHERE f.year IN $years AND f.value > 0
OPTIONAL MATCH (f)-[r:FROM]->(p:Place)
WITH c, f.year AS year, coalesce(p.label, f.origin_as_printed) AS origin, r.relation AS relation, sum(f.value) AS value
RETURN c.label AS input, year, origin, relation, round(value) AS value_pounds
ORDER BY input, year, value_pounds DESC;

// 3. Urquhart: ports whose printed export list names the input, by edition
MATCH (c:Commodity)-[:USED_IN]->(:Industry {label: $industry})
MATCH (c)-[:SAME_GOODS_AS*0..3]-(x:Commodity)
OPTIONAL MATCH (x)-[:INCLUDES*0..3]->(down:Commodity)
WITH c, collect(DISTINCT down) AS series
UNWIND series AS s
MATCH (l:Listing {direction: 'export'})-[:OF]->(s)
MATCH (l)-[:AT]->(p:Port)
WITH c, p, collect(DISTINCT l.edition) AS editions
RETURN c.label AS input, p.name AS port, editions,
       CASE WHEN 1892 IN editions AND NOT (1869 IN editions OR 1875 IN editions) THEN 'new by 1892'
            WHEN (1869 IN editions OR 1875 IN editions) AND NOT 1892 IN editions THEN 'dropped by 1892'
            ELSE '' END AS change
ORDER BY input, port;

// 4. Text claims (first pass, Qwen): where the input was produced or shipped, by period of printing
MATCH (c:Commodity)-[:USED_IN]->(:Industry {label: $industry})
MATCH (c)-[:SAME_GOODS_AS*0..3]-(x:Commodity)
OPTIONAL MATCH (x)-[:INCLUDES*0..3]->(down:Commodity)
WITH c, collect(DISTINCT down) AS series
UNWIND series AS s
MATCH (k:Claim)-[:OF]->(s) WHERE k.claim_type IN ['produced_in', 'exported_from', 'shipped_via']
MATCH (k)-[n:NAMES_PLACE]->(p:Place)
WITH c, p, CASE WHEN k.year_printed IS NULL THEN 'undated' WHEN k.year_printed <= 1885 THEN 'to 1885'
                WHEN k.year_printed <= 1915 THEN '1886-1915' ELSE 'after 1915' END AS period,
     count(DISTINCT left(k.quote, 80)) AS claims, collect(DISTINCT k.volume_id + ' p.' + k.page)[0..3] AS e_g
RETURN c.label AS input, period, p.label AS place, claims, e_g
ORDER BY input, period, claims DESC;
