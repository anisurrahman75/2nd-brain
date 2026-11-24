WITH RECURSIVE
-- INCLUDE cohort.inc.sql
, bounds AS (
  SELECT collection_type,collection_id, MIN(time) first_event, MAX(time) last_event,
    ARRAY_AGG(type IGNORE NULLS ORDER BY time DESC,type DESC LIMIT 1)[SAFE_OFFSET(0)] last_type
  FROM collections GROUP BY collection_type,collection_id
), meta AS (
  SELECT collection_id,
    IF(COUNT(DISTINCT NULLIF(user,''))=1,MAX(NULLIF(user,'')),NULL) AS usr,
    IF(COUNT(DISTINCT NULLIF(collection_logical_name,''))=1,MAX(NULLIF(collection_logical_name,'')),NULL) AS logical,
    IF(COUNT(DISTINCT NULLIF(parent_collection_id,0))=1,MAX(NULLIF(parent_collection_id,0)),NULL) AS parent,
    COUNT(DISTINCT NULLIF(user,''))>1 OR COUNT(DISTINCT NULLIF(collection_logical_name,''))>1
      OR COUNT(DISTINCT NULLIF(parent_collection_id,0))>1 AS ambiguous,
    ARRAY_AGG(vertical_scaling IGNORE NULLS ORDER BY time DESC,vertical_scaling LIMIT 1)[SAFE_OFFSET(0)] AS scaling,
    LOGICAL_OR(COALESCE(alloc_collection_id,0)!=0) AS uses_alloc
  FROM collections WHERE collection_type=0 AND time<=1815000000000 GROUP BY collection_id
), links AS (
  SELECT collection_id,parent AS peer FROM meta WHERE parent IS NOT NULL AND parent!=collection_id
  UNION DISTINCT
  SELECT collection_id,MIN(collection_id) OVER(PARTITION BY usr,logical) FROM meta
  WHERE usr IS NOT NULL AND logical IS NOT NULL
), edges AS (
  SELECT collection_id,peer FROM links WHERE collection_id!=peer
  UNION DISTINCT SELECT peer,collection_id FROM links WHERE collection_id!=peer
), reports AS (
  SELECT i.collection_id,h.covered AND h.days_seen=7 AND h.positive_scale AS next_history
  FROM issuable i JOIN weekly h ON h.collection_id=i.collection_id AND h.w=2
  WHERE i.w=1 AND h.covered
), paths AS (
  SELECT collection_id,collection_id AS node,[collection_id] AS visited FROM reports
  UNION ALL
  SELECT p.collection_id,e.peer, ARRAY_CONCAT(p.visited,[e.peer]) FROM paths p
  JOIN edges e ON e.collection_id=p.node WHERE e.peer NOT IN UNNEST(p.visited)
), families AS (
  SELECT collection_id,MIN(node) AS family FROM paths GROUP BY collection_id
), donors AS (
  SELECT r.*,m.* EXCEPT(collection_id),f.family,NOT m.ambiguous AND m.logical IS NOT NULL AND m.usr IS NOT NULL AS identifiable
  FROM reports r JOIN meta m USING(collection_id) JOIN families f USING(collection_id)
), support AS (
  SELECT d.collection_id,COUNTIF(b.identifiable AND d.identifiable AND b.family!=d.family) unrelated,
    COUNTIF(b.identifiable AND d.identifiable AND b.usr=d.usr AND b.logical=d.logical) related
  FROM donors d LEFT JOIN donors b ON b.collection_id!=d.collection_id GROUP BY d.collection_id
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
  UNION ALL SELECT CONCAT('day21_vertical_',CAST(COALESCE(scaling,0) AS STRING)),COUNT(*) FROM donors GROUP BY scaling
  UNION ALL SELECT 'eligible_days7_28', COUNT(*)
  FROM reports JOIN weekly USING(collection_id) WHERE next_history AND w=3 AND covered
  UNION ALL SELECT CONCAT('observed_instance_time_week_',CAST(w AS STRING)),SUM(observed_us)/3600000000 FROM coverage GROUP BY w
  UNION ALL SELECT CONCAT('observed_cpu_unit_hours_week_',CAST(w AS STRING)),SUM(cpu_hours) FROM coverage GROUP BY w
)
SELECT 'CELL' AS cell,metric,SUM(value) AS value FROM metrics GROUP BY metric ORDER BY metric
