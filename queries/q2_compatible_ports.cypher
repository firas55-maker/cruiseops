// Q2 - Ports compatible with the ship (draft and length), via COMPATIBLE_WITH.
MATCH (s:Ship {project: 'cruiseops'})
MATCH (p:Port {project: 'cruiseops'})
RETURN p.name AS port, p.scheduled AS scheduled, p.max_draft AS max_draft,
       p.max_loa AS max_loa, EXISTS { (s)-[:COMPATIBLE_WITH]->(p) } AS compatible
ORDER BY scheduled DESC, port
