// The Economist on one commodity: checked events first, then unread leads. Set $good (a Commodity or Substance label) and $years.
// Leads are a model's unread records: read page_url before using one (CLAUDE.md, "Leads are not facts").
:param good => 'Jute';
:param years => [1843, 1916];
MATCH (c:Commodity|Substance) WHERE c.label = $good
OPTIONAL MATCH (c)-[:SAME_GOODS_AS|FORM_OF|INCLUDES]-(d)
WITH collect(DISTINCT c) + collect(DISTINCT d) AS goods
UNWIND goods AS g
MATCH (e:Event)-[a:ABOUT]->(g) WHERE $years[0] <= e.issue_year <= $years[1]
OPTIONAL MATCH (e)-[p:AT_PLACE]->(pl:Place)
WITH e, collect(DISTINCT g.label + CASE a.relation WHEN 'made_of' THEN ' (made of)' ELSE '' END) AS goods, collect(DISTINCT pl.label + ' (' + p.role + ')') AS places
RETURN 'checked event' AS tier, e.issue_date AS issue, e.type AS type, e.relation AS relation, e.status AS status, e.certainty AS certainty, e.summary AS summary, goods, places, e.page_url AS page
ORDER BY e.issue_year;
MATCH (c:Commodity|Substance) WHERE c.label = $good
OPTIONAL MATCH (c)-[:SAME_GOODS_AS|FORM_OF|INCLUDES]-(d)
WITH collect(DISTINCT c) + collect(DISTINCT d) AS goods
UNWIND goods AS g
MATCH (e:Lead)-[:LEAD_ABOUT]->(g) WHERE $years[0] <= e.issue_year <= $years[1]
WITH DISTINCT e
RETURN 'UNREAD LEAD' AS tier, e.issue_date AS issue, e.type AS type, e.relation AS relation, e.status AS status, e.doubts AS doubts, e.summary AS summary, e.quote AS quote, e.page_url AS page
ORDER BY e.issue_year;
