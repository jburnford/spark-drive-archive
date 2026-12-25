// Residue neighbours: works on the London map whose trade takes a material, set against the works whose
// trade yields it, on the same map edition, by distance.
//   bash scripts/cypher.sh < scripts/queries/residue_neighbours.cypher
// Set $material (a Material id, e.g. mat:spent_tan), $radius (metres), and the two name filters.
//
// $user_name and $maker_name are regular expressions on the works' printed names ('.*' for all). They matter:
// a map industry is broad (tanners sit with curriers and furriers; white-lead works with every paint and
// metal works), so without them every works of the industry counts. With '.*' on both sides the residue's own
// trade also appears as its user (tanners put spent bark back in the pits).
//
// What the result is: nearness on the map, and nothing more. It never shows that the material passed from
// one works to the other; that needs a source that says so. A works reaches a material through its map
// industry and that industry's proposed trades (narrowed to the processes the trades table names), so a
// "user" is a works of a kind that could have used it, and a "maker" a works of a kind that yielded it.
// Links that do not count (foreign, carried-over or former practice) are left out on both sides.
:param material => 'mat:spent_tan';
:param radius => 1000;
:param user_name => '(?i).*white lead.*';
:param maker_name => '(?i).*tan(n|yard).*';

// 1. The links behind the two sides
MATCH (p)-[l:TAKES|YIELDS]->(m:Material {id: $material}) WHERE l.counts
RETURN type(l) AS side, CASE WHEN p:Trade THEN '(the trade as a whole)' ELSE p.label END AS process,
       l.slice AS slice, l.citation AS source
ORDER BY side, process, slice;

// 2. Each user works: its nearest maker on the same edition, and the makers within $radius
MATCH (u:Works) WHERE u.name =~ $user_name
MATCH (u)-[:CLASSED_AS]->(:MapIndustry)-[ut:MAY_BE_TRADE]->(t1:Trade)
CALL { WITH t1, ut MATCH (p:Process)-[:IN_TRADE]->(t1) WHERE coalesce(ut.processes, '') = '' OR p.id IN split(ut.processes, ';') RETURN p
       UNION WITH t1 RETURN t1 AS p }
MATCH (p)-[l:TAKES]->(m:Material {id: $material}) WHERE l.counts
WITH DISTINCT u, m
MATCH (k:Works {edition: u.edition})-[:CLASSED_AS]->(:MapIndustry)-[kt:MAY_BE_TRADE]->(t2:Trade)
WHERE k <> u AND k.name =~ $maker_name
CALL { WITH t2, kt MATCH (q:Process)-[:IN_TRADE]->(t2) WHERE coalesce(kt.processes, '') = '' OR q.id IN split(kt.processes, ';') RETURN q
       UNION WITH t2 RETURN t2 AS q }
MATCH (q)-[y:YIELDS]->(m) WHERE y.counts
WITH DISTINCT u, k,
     round(point.distance(point({longitude: u.lon, latitude: u.lat}), point({longitude: k.lon, latitude: k.lat}))) AS metres
ORDER BY metres
WITH u, collect({works: k.id, name: k.name, metres: metres}) AS makers
RETURN u.edition AS edition, u.id AS user_works, u.name AS user_name,
       makers[0].name AS nearest_maker, makers[0].works AS nearest_maker_id, toInteger(makers[0].metres) AS nearest_metres,
       size([x IN makers WHERE x.metres <= $radius]) AS makers_within_radius, size(makers) AS makers_on_edition
ORDER BY edition, nearest_metres;
