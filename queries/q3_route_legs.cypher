// Q3 - Legs of the route, in order, with their ports.
MATCH (:Route {project: 'cruiseops'})-[h:HAS_LEG]->(l:Leg)
MATCH (l)-[:DEPARTS_FROM]->(a:Port)
MATCH (l)-[:ARRIVES_AT]->(b:Port)
RETURN h.order AS leg_order, l.id AS leg_id, a.name AS from_port, b.name AS to_port,
       l.distance_nm AS distance_nm, l.avail_h AS avail_h
ORDER BY leg_order
