// Q6 - Sensitive zones: peak wave height above $hs_threshold, or a speed cap.
MATCH (z:WeatherZone {project: 'cruiseops'})
OPTIONAL MATCH (r:Regulation)-[:APPLIES_TO]->(z) WHERE r.speed_cap_kn IS NOT NULL
WITH z, min(r.speed_cap_kn) AS cap
WITH z, cap, CASE WHEN coalesce(z.hs_max_calm, 0) > coalesce(z.hs_max_storm, 0)
                  THEN coalesce(z.hs_max_calm, 0) ELSE coalesce(z.hs_max_storm, 0) END AS peak
WHERE peak > $hs_threshold OR cap IS NOT NULL
RETURN z.name AS zone, peak AS hs_max, cap AS speed_cap_kn
ORDER BY zone
