-- Read-only SQLite audit for one owner, supplied by the local report.
WITH places AS (SELECT * FROM saved_places WHERE owner_id=:owner),
sources AS (SELECT * FROM saved_place_sources WHERE owner_id=:owner),
routes AS (SELECT * FROM trips WHERE owner_id=:owner),
stops AS (SELECT s.* FROM trip_stops s JOIN routes t ON t.id=s.trip_id)
SELECT 'saved_places' AS metric, count(*) AS n FROM places
UNION ALL SELECT 'without_city',count(*) FROM places WHERE nullif(trim(city),'') IS NULL
UNION ALL SELECT 'without_country_code',count(*) FROM places WHERE nullif(trim(country_code),'') IS NULL
UNION ALL SELECT 'without_pin',count(*) FROM places WHERE lat IS NULL OR lon IS NULL
UNION ALL SELECT 'source_links',count(*) FROM sources
UNION ALL SELECT 'saved_places_with_source',count(*) FROM places p WHERE EXISTS
 (SELECT 1 FROM sources s WHERE s.owner_id=p.owner_id AND s.place_id=p.id)
UNION ALL SELECT 'trips',count(*) FROM routes
UNION ALL SELECT 'trips_missing_country',count(*) FROM routes WHERE nullif(trim(destination_country_code),'') IS NULL
UNION ALL SELECT 'stops',count(*) FROM stops
UNION ALL SELECT 'unmatched_stops',count(*) FROM stops s JOIN routes t ON t.id=s.trip_id
 LEFT JOIN places p ON p.owner_id=t.owner_id AND p.id=s.place_id WHERE p.id IS NULL
UNION ALL SELECT 'jobs',count(*) FROM extraction_jobs WHERE owner=:owner;
