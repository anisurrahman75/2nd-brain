-- Reduce incoming labels along real edges before comparing them with the
-- current labels. Joining the two label tables on inequality first is quadratic.
CREATE OR REPLACE TABLE frontier AS
WITH proposed AS MATERIALIZED (
    SELECT e.peer AS collection_id, min(v.family) AS family
    FROM frontier v JOIN edges e USING (collection_id)
    GROUP BY e.peer
)
SELECT p.* FROM proposed p JOIN families f USING (collection_id)
WHERE p.family < f.family;
UPDATE families SET family=i.family FROM frontier i WHERE families.collection_id=i.collection_id;
SELECT count(*) FROM frontier;
