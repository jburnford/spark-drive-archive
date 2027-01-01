// Commodity chain: where an industry's inputs came from, across every layer of the graph.
//   bash scripts/cypher.sh < scripts/queries/commodity_chain.cypher
// Change the two parameters, then read the four result tables in turn.
// Each input reaches the sources through its series, and every row says how (`how`):
//   input            the concept the end-use network names
//   same goods       a heading curated as the same goods (Oil Coco-nut = Cocoa-nut Oil)
//   narrower kind    a grade, sort or part included in the input's heading
//   joint heading    a heading that includes the input with other goods ("Madder, Madder Root, Garancine, and
//                    Munjeet" for Madder; "Tallow and Stearine" for Tallow): its figures are not all the input's
//   printed with it  another part of such a joint heading (Madder Root for Madder; Stearine for Tallow): a related
//                    good, shown so it is not missed, never to be added to the input's total without reading it
//   substance: …     (claims only) a claim that names the substance, not one heading ("rubber", "tin")
:param industry => 'Calico Cloth & Calico Printing';
:param years => [1870, 1899];

// 1. Inputs and their series
MATCH (c:Commodity)-[u:USED_IN]->(:Industry {label: $industry})
MATCH (c)-[:SAME_GOODS_AS*0..3]-(x:Commodity)
OPTIONAL MATCH (x)-[:INCLUDES*0..3]->(down:Commodity)
OPTIONAL MATCH (up:Commodity)-[:INCLUDES]->(x)
OPTIONAL MATCH (up)-[:INCLUDES]->(sib:Commodity)
WITH c, u, collect(DISTINCT x) AS xs, collect(DISTINCT down) AS downs, collect(DISTINCT up) AS ups,
     collect(DISTINCT sib) AS sibs
RETURN c.id AS input_id, c.label AS input, u.role_label AS role, u.citation AS evidence,
       [s IN xs WHERE s <> c | s.label] AS same_goods,
       [s IN downs WHERE NOT s IN xs | s.label] AS narrower_kinds,
       [s IN ups | s.label] AS joint_headings,
       [s IN sibs WHERE NOT s IN xs AND NOT s IN downs AND NOT s IN ups | s.label] AS printed_with_it
ORDER BY role, input;

// 1b. What the industry makes, of the goods in the vocabulary (never counted among its inputs below)
MATCH (c:Commodity)-[u:PRODUCT_OF]->(:Industry {label: $industry})
RETURN c.id AS product_id, c.label AS product, u.citation AS evidence, u.quote AS quote
ORDER BY product;

// 2. CUST 4: value by origin (place as it was) in each year, by the heading it was printed under.
//    A commodity-year whose value is known to be short (f.withheld, see layer2_llm/cust4/cust4_values_withheld.tsv)
//    is returned with value_pounds null and the reason in `withheld`: do not add it up or chart it.
MATCH (c:Commodity)-[:USED_IN]->(:Industry {label: $industry})
MATCH (c)-[:SAME_GOODS_AS*0..3]-(x:Commodity)
OPTIONAL MATCH (x)-[:INCLUDES*0..3]->(down:Commodity)
OPTIONAL MATCH (up:Commodity)-[:INCLUDES]->(x)
OPTIONAL MATCH (up)-[:INCLUDES]->(sib:Commodity)
WITH c, collect(DISTINCT x) AS xs, collect(DISTINCT down) AS downs, collect(DISTINCT up) AS ups,
     collect(DISTINCT sib) AS sibs
WITH c, [s IN downs | {s: s, how: CASE WHEN s = c THEN 'input' WHEN s IN xs THEN 'same goods' ELSE 'narrower kind' END}]
      + [s IN ups | {s: s, how: 'joint heading'}]
      + [s IN sibs WHERE NOT s IN xs AND NOT s IN downs AND NOT s IN ups | {s: s, how: 'printed with it'}] AS series
UNWIND series AS m
WITH c, m.s AS s, m.how AS how
MATCH (f:Flow)-[:OF]->(s) WHERE f.year IN $years AND f.value > 0
OPTIONAL MATCH (f)-[r:FROM]->(p:Place)
WITH c, how, s.label AS heading, f.year AS year, coalesce(p.label, f.origin_as_printed) AS origin,
     r.relation AS relation, f.withheld AS withheld, sum(f.value) AS value,
     count(*) AS flows, count(f.quantity) AS with_q, sum(f.quantity) AS q, collect(DISTINCT f.quantity_unit) AS units
RETURN c.label AS input, how, heading, year, origin, relation,
       CASE WHEN withheld IS NULL THEN round(value) END AS value_pounds,
       // only when every line has a quantity, all in one unit (weights in lb: 112 to the cwt)
       CASE WHEN with_q = flows AND size(units) = 1 THEN round(q) END AS quantity,
       CASE WHEN with_q = flows AND size(units) = 1 THEN units[0] END AS quantity_unit, withheld
ORDER BY input, how, heading, year, value_pounds DESC;

// 3. Urquhart: ports whose printed export list names the input, by edition
MATCH (c:Commodity)-[:USED_IN]->(:Industry {label: $industry})
MATCH (c)-[:SAME_GOODS_AS*0..3]-(x:Commodity)
OPTIONAL MATCH (x)-[:INCLUDES*0..3]->(down:Commodity)
OPTIONAL MATCH (up:Commodity)-[:INCLUDES]->(x)
OPTIONAL MATCH (up)-[:INCLUDES]->(sib:Commodity)
WITH c, collect(DISTINCT x) AS xs, collect(DISTINCT down) AS downs, collect(DISTINCT up) AS ups,
     collect(DISTINCT sib) AS sibs
WITH c, [s IN downs | {s: s, how: CASE WHEN s = c THEN 'input' WHEN s IN xs THEN 'same goods' ELSE 'narrower kind' END}]
      + [s IN ups | {s: s, how: 'joint heading'}]
      + [s IN sibs WHERE NOT s IN xs AND NOT s IN downs AND NOT s IN ups | {s: s, how: 'printed with it'}] AS series
UNWIND series AS m
WITH c, m.s AS s, m.how AS how
MATCH (l:Listing {direction: 'export'})-[:OF]->(s)
MATCH (l)-[:AT]->(p:Port)
WITH c, p, collect(DISTINCT how + ': ' + l.item_as_printed)[0..3] AS printed, collect(DISTINCT l.edition) AS editions
RETURN c.label AS input, p.name AS port, editions,
       CASE WHEN 1892 IN editions AND NOT (1869 IN editions OR 1875 IN editions) THEN 'new by 1892'
            WHEN (1869 IN editions OR 1875 IN editions) AND NOT 1892 IN editions THEN 'dropped by 1892'
            ELSE '' END AS change, printed
ORDER BY input, port;

// 4. INDEX ONLY, not evidence: pages where a model (Qwen) read that the input was produced or shipped at a place.
//    About one claim in ten may be wrong. Read the page before using any of them.
MATCH (c:Commodity)-[:USED_IN]->(:Industry {label: $industry})
MATCH (c)-[:SAME_GOODS_AS*0..3]-(x:Commodity)
OPTIONAL MATCH (x)-[:INCLUDES*0..3]->(down:Commodity)
OPTIONAL MATCH (up:Commodity)-[:INCLUDES]->(x)
OPTIONAL MATCH (up)-[:INCLUDES]->(sib:Commodity)
OPTIONAL MATCH (c)-[:FORM_OF]->(sub:Substance {claims_may_link: true})
WITH c, sub, collect(DISTINCT x) AS xs, collect(DISTINCT down) AS downs, collect(DISTINCT up) AS ups,
     collect(DISTINCT sib) AS sibs
WITH c, sub, [s IN downs | {s: s, how: CASE WHEN s = c THEN 'input' WHEN s IN xs THEN 'same goods' ELSE 'narrower kind' END}]
      + [s IN ups | {s: s, how: 'joint heading'}]
      + [s IN sibs WHERE NOT s IN xs AND NOT s IN downs AND NOT s IN ups | {s: s, how: 'printed with it'}] AS series
CALL (c, sub, series) {
  UNWIND series AS m
  WITH m.s AS s, m.how AS how
  MATCH (k:Claim)-[:OF]->(s)
  RETURN k, how
  UNION
  WITH sub WHERE sub IS NOT NULL
  MATCH (k:Claim)-[:OF_SUBSTANCE]->(sub)
  RETURN k, 'substance: ' + sub.label AS how
}
WITH c, k, how WHERE k.claim_type IN ['produced_in', 'exported_from', 'shipped_via']
MATCH (k)-[n:NAMES_PLACE]->(p:Place)
WITH c, how, p, CASE WHEN k.year_printed IS NULL THEN 'undated' WHEN k.year_printed <= 1885 THEN 'to 1885'
                WHEN k.year_printed <= 1915 THEN '1886-1915' ELSE 'after 1915' END AS period,
     count(DISTINCT left(k.quote, 80)) AS claims, collect(DISTINCT k.volume_id + ' p.' + k.page)[0..3] AS e_g
RETURN c.label AS input, how, period, p.label AS place, claims AS pages_to_read, e_g
ORDER BY input, how, period, pages_to_read DESC;

// 5. The Economist's weekly London market reports: which places were printed with the input, by period.
//    issues = weekly reports naming the place with it; compare with issues_read, since coverage varies by year.
MATCH (c:Commodity)-[:USED_IN]->(:Industry {label: $industry})
MATCH (c)-[:SAME_GOODS_AS*0..3]-(x:Commodity)
WITH c, collect(DISTINCT x) AS xs
UNWIND xs AS s
MATCH (m:MarketReport)-[:OF]->(s)
MATCH (m)-[:NAMES_PLACE]->(p:Place)
WITH c, p, CASE WHEN m.year <= 1860 THEN '1843-1860' WHEN m.year <= 1880 THEN '1861-1880'
                WHEN m.year <= 1893 THEN '1881-1893' WHEN m.year <= 1907 THEN '1894-1907' ELSE '1908-1916' END AS period, m
ORDER BY m.issues DESC
WITH c, p, period, sum(m.issues) AS issues, min(m.year) AS first, max(m.year) AS last,
     collect(m.example_date + ', scan ' + m.example_scan_page + ': ' + m.example)[0] AS e_g
WHERE issues >= 3
RETURN c.label AS input, period, p.label AS place, issues, first, last, e_g
ORDER BY input, period, issues DESC;
