// Q8 - Compliance of a candidate plan.
// $plan = [{leg_id, speed, hs, dep_h, arr_h}]
UNWIND $plan AS item
MATCH (l:Leg {project: 'cruiseops', key: item.leg_id})
MATCH (r:Regulation {project: 'cruiseops'})
WHERE EXISTS { (r)-[:APPLIES_TO]->(l) }
   OR EXISTS { (l)-[:CROSSES]->(:WeatherZone)<-[:APPLIES_TO]-(r) }
   OR EXISTS { (l)-[:DEPARTS_FROM|ARRIVES_AT]->(:Port)<-[:APPLIES_TO]-(r) }
WITH item, r,
     CASE r.kind
       WHEN 'speed_cap' THEN r.limit_value - item.speed
       WHEN 'advisory_speed' THEN r.limit_value - item.speed
       WHEN 'hs_limit' THEN r.limit_value - item.hs
       WHEN 'quiet_hours' THEN
         CASE WHEN (CASE WHEN item.dep_h < item.arr_h THEN item.dep_h ELSE item.arr_h END) - 6.0
                 < 22.0 - (CASE WHEN item.dep_h > item.arr_h THEN item.dep_h ELSE item.arr_h END)
              THEN (CASE WHEN item.dep_h < item.arr_h THEN item.dep_h ELSE item.arr_h END) - 6.0
              ELSE 22.0 - (CASE WHEN item.dep_h > item.arr_h THEN item.dep_h ELSE item.arr_h END)
         END
     END AS margin
RETURN item.leg_id AS leg_id, r.code AS code, r.name AS name, r.kind AS kind,
       CASE WHEN margin IS NULL OR margin >= -0.000000001 THEN 'OK'
            WHEN r.kind = 'advisory_speed' THEN 'ADVISORY'
            ELSE 'VIOLATION' END AS status,
       margin, r.hypothesis AS hypothesis
ORDER BY leg_id, code
