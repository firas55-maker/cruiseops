// Q5 - Weather zones crossed by a leg ($leg_id or null) with calm-case statistics.
MATCH (l:Leg {project: 'cruiseops'})-[c:CROSSES]->(z:WeatherZone)
WHERE $leg_id IS NULL OR l.id = $leg_id
RETURN l.id AS leg_id, z.name AS zone, c.share_pct AS share_pct,
       z.hs_mean_calm AS hs_mean_calm, z.hs_max_calm AS hs_max_calm,
       z.wind_mean_calm AS wind_mean_calm
ORDER BY leg_id, zone
