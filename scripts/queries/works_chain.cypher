// Works chain: from one works on the London map to the trades it may belong to, the materials those trades'
// processes took, the customs headings those materials map to, and where the headings' goods came from.
//   bash scripts/cypher.sh < scripts/queries/works_chain.cypher
// Set $works (an OS record id, e.g. os1893_0565 Bow Bridge Soap Works) and $years, then read the tables in turn.
//
// What the result is: what works of this kind could have used, and where Britain got it. It is never what this
// works bought. Each step carries how far to trust it:
//   classed_by        how the works was put in a map industry (map_label, hand_reading, directory, coder_type)
//   trade_relation    same | part | one_of, and trade_basis (proposed until reviewed). Where the trades table names
//                     processes for the map industry, only those processes are followed
//   process           '(the trade as a whole)' marks a link whose quote names no process. It is kept even where the
//                     map industry is narrowed to some processes, so read it as the trade's, not this works'
//   counts            false for foreign, carried-over or former practice (eligibility.py); table 2 keeps them, marked
//   heading_relation  the crosswalk's word. joint_heading and aggregate mean the value is not all this material's:
//                     read it, never add it to the material in full
//   how               (tables 4-6) how a ledger heading was reached from the mapped one through the concept series:
//                     heading | same goods | narrower kind | joint heading (figures not all the material's).
//                     heading_relation is then that of the mapped heading it was reached from
:param works => 'os1893_0565';
:param years => [1870, 1899];

// 1. The works, the firms named at it, and the trades it may belong to
MATCH (w:Works {id: $works})
OPTIONAL MATCH (w)-[ca:CLASSED_AS]->(mi:MapIndustry)
OPTIONAL MATCH (mi)-[mt:MAY_BE_TRADE]->(t:Trade)
OPTIONAL MATCH (f:Firm)-[na:NAMED_AT]->(w)
RETURN w.id AS works_id, w.name AS works, w.edition AS edition, w.map_type AS map_type, mi.label AS map_industry, ca.basis AS classed_by,
       t.label AS trade, mt.relation AS trade_relation, mt.basis AS trade_basis,
       collect(DISTINCT f.name + ' (' + coalesce(na.check, '') + ')') AS firms
ORDER BY trade;

// 2. What the trades' processes took and yielded, with the source of each link
MATCH (w:Works {id: $works})-[:CLASSED_AS]->(:MapIndustry)-[mt:MAY_BE_TRADE]->(t:Trade)
CALL { WITH t, mt MATCH (p:Process)-[:IN_TRADE]->(t) WHERE coalesce(mt.processes, '') = '' OR p.id IN split(mt.processes, ';') RETURN p
       UNION WITH t RETURN t AS p }
MATCH (p)-[l:TAKES|YIELDS]->(m:Material)
RETURN t.label AS trade, mt.relation AS trade_relation, CASE WHEN p:Trade THEN '(the trade as a whole)' ELSE p.label END AS process, type(l) AS link, m.label AS material,
       l.relation AS role, l.slice AS slice, l.counts AS counts, l.why_not AS why_not, l.grade AS grade,
       l.citation AS citation, l.quote AS quote
ORDER BY trade, process, link, material, slice;

// 3. Materials taken (links that count) and the customs headings they map to; materials with no heading are kept
MATCH (w:Works {id: $works})-[:CLASSED_AS]->(:MapIndustry)-[mt:MAY_BE_TRADE]->(t:Trade)
CALL { WITH t, mt MATCH (p:Process)-[:IN_TRADE]->(t) WHERE coalesce(mt.processes, '') = '' OR p.id IN split(mt.processes, ';') RETURN p
       UNION WITH t RETURN t AS p }
MATCH (p)-[l:TAKES]->(m:Material) WHERE l.counts
OPTIONAL MATCH (m)-[x:MAPS_TO]->(c:Commodity)
RETURN m.label AS material, collect(DISTINCT CASE WHEN p:Trade THEN '(the trade as a whole)' ELSE p.label END) AS processes, collect(DISTINCT l.slice) AS slices,
       c.id AS heading_id, c.label AS heading, x.relation AS heading_relation, x.basis AS heading_basis
ORDER BY material, heading;

// 3b. One step back: a material with no heading that a home process yields (palm-kernel oil from seed crushing,
//     oleine from candle making). The inputs of that process and their headings. Read 'made_by' before using a row:
//     the works did not run that process, and the process took other inputs for other products.
MATCH (w:Works {id: $works})-[:CLASSED_AS]->(:MapIndustry)-[mt:MAY_BE_TRADE]->(t:Trade)
CALL { WITH t, mt MATCH (p:Process)-[:IN_TRADE]->(t) WHERE coalesce(mt.processes, '') = '' OR p.id IN split(mt.processes, ';') RETURN p
       UNION WITH t RETURN t AS p }
MATCH (p)-[l:TAKES]->(m:Material) WHERE l.counts AND NOT (m)-[:MAPS_TO]->(:Commodity)
MATCH (q:Process)-[y:YIELDS]->(m) WHERE y.counts
MATCH (q)-[i:TAKES]->(m2:Material) WHERE i.counts AND i.slice = y.slice
OPTIONAL MATCH (m2)-[x:MAPS_TO]->(c:Commodity)
RETURN DISTINCT m.label AS material, q.label AS made_by, y.slice AS slice, m2.label AS input_of_that_process,
       c.id AS heading_id, c.label AS heading, x.relation AS heading_relation
ORDER BY material, made_by, slice, input_of_that_process, heading;

// 4. CUST 4: value by origin (place as it was) for those headings. Withheld commodity-years return null.
MATCH (w:Works {id: $works})-[:CLASSED_AS]->(:MapIndustry)-[mt:MAY_BE_TRADE]->(t:Trade)
CALL { WITH t, mt MATCH (p:Process)-[:IN_TRADE]->(t) WHERE coalesce(mt.processes, '') = '' OR p.id IN split(mt.processes, ';') RETURN p
       UNION WITH t RETURN t AS p }
MATCH (p)-[l:TAKES]->(m:Material)-[x:MAPS_TO]->(c0:Commodity) WHERE l.counts
WITH DISTINCT m, x, c0
MATCH (c0)-[:SAME_GOODS_AS*0..3]-(sx:Commodity)
OPTIONAL MATCH (sx)-[:INCLUDES*0..3]->(down:Commodity)
OPTIONAL MATCH (up:Commodity)-[:INCLUDES]->(sx)
WITH m, x, c0, collect(DISTINCT sx) AS xs, collect(DISTINCT down) AS downs, collect(DISTINCT up) AS ups
UNWIND [s IN downs | {s: s, how: CASE WHEN s = c0 THEN 'heading' WHEN s IN xs THEN 'same goods' ELSE 'narrower kind' END}]
     + [s IN ups | {s: s, how: 'joint heading'}] AS sr
WITH m, sr.s AS c, collect(DISTINCT {how: sr.how, rel: x.relation}) AS ways
WITH m, c, head([w IN ways WHERE w.how = 'heading'] + [w IN ways WHERE w.how = 'same goods']
                + [w IN ways WHERE w.how = 'narrower kind'] + ways) AS way
WITH m, c, way.how AS how, way.rel AS heading_relation
MATCH (f:Flow)-[:OF]->(c) WHERE f.year IN $years AND f.value > 0
OPTIONAL MATCH (f)-[r:FROM]->(pl:Place)
WITH m.label AS material, heading_relation, how, c.label AS heading, f.year AS year,
     coalesce(pl.label, f.origin_as_printed) AS origin, r.relation AS relation, f.withheld AS withheld,
     sum(f.value) AS value
RETURN material, heading_relation, how, heading, year, origin, relation,
       CASE WHEN withheld IS NULL THEN round(value) END AS value_pounds, withheld
ORDER BY material, heading, year, value_pounds DESC;

// 5. Urquhart: ports whose printed export list names those headings, by edition
MATCH (w:Works {id: $works})-[:CLASSED_AS]->(:MapIndustry)-[mt:MAY_BE_TRADE]->(t:Trade)
CALL { WITH t, mt MATCH (p:Process)-[:IN_TRADE]->(t) WHERE coalesce(mt.processes, '') = '' OR p.id IN split(mt.processes, ';') RETURN p
       UNION WITH t RETURN t AS p }
MATCH (p)-[l:TAKES]->(m:Material)-[x:MAPS_TO]->(c0:Commodity) WHERE l.counts
WITH DISTINCT m, x, c0
MATCH (c0)-[:SAME_GOODS_AS*0..3]-(sx:Commodity)
OPTIONAL MATCH (sx)-[:INCLUDES*0..3]->(down:Commodity)
OPTIONAL MATCH (up:Commodity)-[:INCLUDES]->(sx)
WITH m, x, c0, collect(DISTINCT sx) AS xs, collect(DISTINCT down) AS downs, collect(DISTINCT up) AS ups
UNWIND [s IN downs | {s: s, how: CASE WHEN s = c0 THEN 'heading' WHEN s IN xs THEN 'same goods' ELSE 'narrower kind' END}]
     + [s IN ups | {s: s, how: 'joint heading'}] AS sr
WITH m, sr.s AS c, collect(DISTINCT {how: sr.how, rel: x.relation}) AS ways
WITH m, c, head([w IN ways WHERE w.how = 'heading'] + [w IN ways WHERE w.how = 'same goods']
                + [w IN ways WHERE w.how = 'narrower kind'] + ways) AS way
WITH m, c, way.how AS how, way.rel AS heading_relation
MATCH (li:Listing)-[:OF]->(c) WHERE li.direction = 'export'
MATCH (li)-[:AT]->(po:Port)
RETURN m.label AS material, heading_relation, how, c.label AS heading, li.edition AS edition,
       collect(DISTINCT po.name) AS ports
ORDER BY material, heading, edition;

// 6. INDEX ONLY, not evidence: pages where a model (Qwen) read that those headings' goods were produced or shipped at a
//    place, by period of printing. About one claim in ten may be wrong. Read the page before using any of them.
MATCH (w:Works {id: $works})-[:CLASSED_AS]->(:MapIndustry)-[mt:MAY_BE_TRADE]->(t:Trade)
CALL { WITH t, mt MATCH (p:Process)-[:IN_TRADE]->(t) WHERE coalesce(mt.processes, '') = '' OR p.id IN split(mt.processes, ';') RETURN p
       UNION WITH t RETURN t AS p }
MATCH (p)-[l:TAKES]->(m:Material)-[x:MAPS_TO]->(c0:Commodity) WHERE l.counts
WITH DISTINCT m, x, c0
MATCH (c0)-[:SAME_GOODS_AS*0..3]-(sx:Commodity)
OPTIONAL MATCH (sx)-[:INCLUDES*0..3]->(down:Commodity)
OPTIONAL MATCH (up:Commodity)-[:INCLUDES]->(sx)
WITH m, x, c0, collect(DISTINCT sx) AS xs, collect(DISTINCT down) AS downs, collect(DISTINCT up) AS ups
UNWIND [s IN downs | {s: s, how: CASE WHEN s = c0 THEN 'heading' WHEN s IN xs THEN 'same goods' ELSE 'narrower kind' END}]
     + [s IN ups | {s: s, how: 'joint heading'}] AS sr
WITH m, sr.s AS c, collect(DISTINCT {how: sr.how, rel: x.relation}) AS ways
WITH m, c, head([w IN ways WHERE w.how = 'heading'] + [w IN ways WHERE w.how = 'same goods']
                + [w IN ways WHERE w.how = 'narrower kind'] + ways) AS way
WITH m, c, way.how AS how, way.rel AS heading_relation
MATCH (cl:Claim)-[:OF]->(c)
WHERE cl.claim_type IN ['produced_in', 'exported_from', 'shipped_via']
MATCH (cl)-[:NAMES_PLACE]->(pl:Place)
WITH m, c, how, pl, CASE WHEN cl.year_printed IS NULL THEN 'undated' WHEN cl.year_printed <= 1885 THEN 'to 1885'
               WHEN cl.year_printed <= 1915 THEN '1886-1915' ELSE 'after 1915' END AS period,
     count(DISTINCT left(cl.quote, 80)) AS pages_to_read, collect(DISTINCT cl.volume_id + ' p.' + cl.page)[0..3] AS e_g
RETURN m.label AS material, how, c.label AS heading, period, pl.label AS place, pages_to_read, e_g
ORDER BY material, period, pages_to_read DESC;
