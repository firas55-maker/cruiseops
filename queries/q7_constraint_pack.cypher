// Q7 - Constraint pack per leg consumed by the optimiser.
MATCH (l:Leg {project: 'cruiseops'})-[:DEPARTS_FROM]->(a:Port)
MATCH (l)-[:ARRIVES_AT]->(b:Port)
OPTIONAL MATCH (r:Regulation {project: 'cruiseops'})
WHERE EXISTS { (r)-[:APPLIES_TO]->(l) }
   OR EXISTS { (l)-[:CROSSES]->(:WeatherZone)<-[:APPLIES_TO]-(r) }
   OR EXISTS { (l)-[:DEPARTS_FROM|ARRIVES_AT]->(:Port)<-[:APPLIES_TO]-(r) }
WITH l, a, b, min(r.speed_cap_kn) AS cap,
     min(CASE WHEN r.kind = 'hs_limit' THEN r.limit_value END) AS hs_limit
RETURN l.id AS leg_id, cap AS speed_cap_kn, hs_limit, a.name AS from_port,
       a.open_h AS from_open_h, a.close_h AS from_close_h, b.name AS to_port,
       b.open_h AS to_open_h, b.close_h AS to_close_h, b.min_stay_h AS min_stay_h
ORDER BY leg_id
