-- Include non-donors and parent IDs with no metadata in the day-21 graph.
CREATE TABLE keys AS SELECT DISTINCT collection_id, parent_collection_id,
       nullif("user",'') usr, nullif(collection_logical_name,'') logical
FROM read_parquet(getvariable('collections'))
WHERE collection_type=0 AND time<=day_start(21);
CREATE TABLE edges AS
WITH links AS (
    SELECT collection_id, parent_collection_id peer FROM keys WHERE parent_collection_id<>0
    UNION ALL
    SELECT collection_id,min(collection_id) OVER (PARTITION BY usr,logical) FROM keys
    WHERE usr IS NOT NULL AND logical IS NOT NULL
)
SELECT DISTINCT collection_id,peer FROM links WHERE collection_id<>peer
UNION SELECT peer,collection_id FROM links WHERE collection_id<>peer;
CREATE TABLE families AS SELECT DISTINCT collection_id,collection_id AS family FROM edges;
CREATE TABLE frontier AS FROM families;
