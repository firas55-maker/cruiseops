// Q4 - Regulations applicable to a leg ($leg_id, or null for all legs):
// attached to the leg itself, to a zone it crosses, or to one of its ports.
MATCH (l:Leg {project: 'cruiseops'})
WHERE $leg_id IS NULL OR l.id = $leg_id
MATCH (r:Regulation {project: 'cruiseops'})
WHERE EXISTS { (r)-[:APPLIES_TO]->(l) }
   OR EXISTS { (l)-[:CROSSES]->(:WeatherZone)<-[:APPLIES_TO]-(r) }
   OR EXISTS { (l)-[:DEPARTS_FROM|ARRIVES_AT]->(:Port)<-[:APPLIES_TO]-(r) }
RETURN l.id AS leg_id, r.code AS code, r.name AS name, r.type AS type, r.kind AS kind,
       r.limit_value AS limit_value, r.hypothesis AS hypothesis
ORDER BY leg_id, code
