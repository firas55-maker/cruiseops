// Q1 - Ship card: main characteristics of the project ship.
MATCH (s:Ship {project: 'cruiseops'})
RETURN s.name AS name, s.imo AS imo, s.loa AS loa, s.beam AS beam, s.draft AS draft,
       s.gt AS gt, s.pax AS pax, s.v_service AS v_service, s.v_max AS v_max,
       s.v_min AS v_min, s.k_fuel AS k_fuel
