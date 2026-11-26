-- Propagate only improved minimum labels. Each frontier contains at most
-- one label per node, including parent IDs without their own metadata.
CREATE TEMP TABLE edges AS
WITH seen AS (
  SELECT collection_id,parent_collection_id,user,collection_logical_name
  FROM `google.com:google-cluster-data.clusterdata_2019_CELL.collection_events`
  WHERE collection_type=0 AND time<=1815000000000
), links AS (
  SELECT collection_id,parent_collection_id AS peer FROM seen WHERE parent_collection_id!=0
  UNION DISTINCT
  SELECT collection_id,MIN(collection_id) OVER(PARTITION BY user,collection_logical_name)
  FROM seen WHERE user!='' AND collection_logical_name!=''
)
SELECT collection_id,peer FROM links WHERE collection_id!=peer
UNION DISTINCT SELECT peer,collection_id FROM links WHERE collection_id!=peer;

CREATE TEMP TABLE families AS SELECT DISTINCT collection_id,collection_id AS family FROM edges;
CREATE TEMP TABLE frontier AS SELECT * FROM families;
WHILE EXISTS (SELECT 1 FROM frontier) DO
  CREATE OR REPLACE TEMP TABLE improved AS
    SELECT e.peer AS collection_id, MIN(v.family) AS family
    FROM frontier v JOIN edges e USING(collection_id) JOIN families f ON f.collection_id=e.peer
    WHERE v.family<f.family GROUP BY e.peer;
  UPDATE families f SET family=i.family FROM improved i WHERE f.collection_id=i.collection_id;
  CREATE OR REPLACE TEMP TABLE frontier AS SELECT * FROM improved;
END WHILE;

WITH
-- INCLUDE cohort.inc.sql
, bounds AS (
  SELECT collection_type,collection_id, MIN(time) first_event, MAX(time) last_event,
    ARRAY_AGG(type IGNORE NULLS ORDER BY time DESC,type DESC LIMIT 1)[SAFE_OFFSET(0)] last_type
  FROM collections GROUP BY collection_type,collection_id
), meta AS (
  SELECT collection_id,
    IF(COUNT(DISTINCT NULLIF(user,''))=1,MAX(NULLIF(user,'')),NULL) AS usr,
    IF(COUNT(DISTINCT NULLIF(collection_logical_name,''))=1,MAX(NULLIF(collection_logical_name,'')),NULL) AS logical,
    COUNTIF(NULLIF(user,'') IS NOT NULL AND NULLIF(collection_logical_name,'') IS NOT NULL)>0 AS has_pair,
    COUNT(DISTINCT NULLIF(user,''))>1 OR COUNT(DISTINCT NULLIF(collection_logical_name,''))>1
      OR COUNT(DISTINCT NULLIF(parent_collection_id,0))>1 AS ambiguous,
    ARRAY_AGG(vertical_scaling IGNORE NULLS ORDER BY time DESC,vertical_scaling LIMIT 1)[SAFE_OFFSET(0)] AS scaling,
    LOGICAL_OR(COALESCE(alloc_collection_id,0)!=0) AS uses_alloc
  FROM collections WHERE collection_type=0 AND time<=1815000000000 GROUP BY collection_id
), reports AS (
  SELECT i.collection_id,h.covered AND h.days_seen=7 AND h.positive_scale AS next_history
  FROM issuable i JOIN weekly h ON h.collection_id=i.collection_id AND h.w=2
  WHERE i.w=1 AND h.covered
), donors AS (
  SELECT r.*,m.* EXCEPT(collection_id),COALESCE(f.family,r.collection_id) AS family,
         COALESCE(NOT m.ambiguous AND m.has_pair,FALSE) AS identifiable
  FROM reports r LEFT JOIN meta m USING(collection_id) LEFT JOIN families f USING(collection_id)
), support AS (
  SELECT collection_id,next_history,
    IF(identifiable,COUNTIF(identifiable) OVER ()-COUNTIF(identifiable) OVER (PARTITION BY family),0) AS unrelated,
    IF(identifiable,COUNTIF(identifiable) OVER (PARTITION BY usr,logical)-1,0) AS related
  FROM donors
), metrics AS (
  SELECT CONCAT('collection_type_',COALESCE(CAST(collection_type AS STRING),'unknown')) metric,COUNT(*) value
  FROM bounds GROUP BY metric
  UNION ALL SELECT 'observed_event_span_ge28d',COUNTIF(last_event-first_event>=2419200000000) FROM bounds WHERE collection_type=0
  UNION ALL SELECT 'left_censored_jobs',COUNTIF(first_event=0) FROM bounds WHERE collection_type=0
  UNION ALL SELECT 'right_censored_jobs',COUNTIF(last_type NOT IN (4,5,6,7,8)) FROM bounds WHERE collection_type=0
  UNION ALL SELECT 'day14_jobs_inside_alloc',COUNT(DISTINCT collection_id) FROM collections
    WHERE collection_type=0 AND time<=1210200000000 AND alloc_collection_id!=0
  UNION ALL SELECT 'day14_unknown_active_request',COUNTIF(missing_req>0) FROM initial WHERE w=1
  UNION ALL SELECT 'day14_heterogeneous_active_request',COUNTIF(different_req>1) FROM initial WHERE w=1
  UNION ALL SELECT 'day14_known_common_request',COUNTIF(missing_req=0 AND different_req=1) FROM initial WHERE w=1
  UNION ALL SELECT 'day14_issuable',COUNT(*) FROM issuable WHERE w=1
  UNION ALL SELECT 'day21_closed_reports',COUNT(*) FROM donors
  UNION ALL SELECT 'day21_independent_known_families',COUNT(DISTINCT IF(identifiable,family,NULL)) FROM donors
  UNION ALL SELECT 'day21_unknown_family_jobs',COUNTIF(NOT identifiable) FROM donors
  UNION ALL SELECT 'day21_related_supported',COUNTIF(related>0) FROM support
  UNION ALL SELECT 'day21_unrelated_supported',COUNTIF(unrelated>0) FROM support
  UNION ALL SELECT CONCAT('day21_vertical_',COALESCE(CAST(scaling AS STRING),'unknown')),COUNT(*) FROM donors GROUP BY scaling
  UNION ALL SELECT CONCAT('day21_target_',CAST(collection_id AS STRING),'_unrelated'),unrelated FROM support
  UNION ALL SELECT CONCAT('day21_target_',CAST(collection_id AS STRING),'_related'),related FROM support
  UNION ALL SELECT CONCAT('day21_target_',CAST(collection_id AS STRING),'_update'),CAST(next_history AS INT64) FROM support
  UNION ALL SELECT CONCAT('observed_instance_hours_week_',CAST(w AS STRING)),SUM(observed_instance_hours) FROM coverage GROUP BY w
  UNION ALL SELECT 'eligible_days7_28', COUNT(*)
  FROM reports JOIN weekly USING(collection_id) WHERE next_history AND w=3 AND covered
  UNION ALL SELECT CONCAT('observed_instance_time_week_',CAST(w AS STRING)),SUM(observed_us)/3600000000 FROM coverage GROUP BY w
  UNION ALL SELECT CONCAT('observed_cpu_unit_hours_week_',CAST(w AS STRING)),SUM(cpu_hours) FROM coverage GROUP BY w
)
SELECT 'CELL' AS cell,metric,SUM(value) AS value FROM metrics GROUP BY metric ORDER BY metric
