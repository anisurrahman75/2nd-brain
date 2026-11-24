-- Whole trace. No one-report coverage, duration or homogeneous-request filters.
WITH events AS (
  SELECT collection_id,time,type,vertical_scaling
  FROM `google.com:google-cluster-data.clusterdata_2019_CELL.collection_events`
  WHERE collection_type=0
), horizon AS (SELECT MAX(time) AS trace_end FROM events),
jobs AS (
  SELECT collection_id,MIN(time) AS first_event,MAX(time) AS last_event,
         ARRAY_AGG(type IGNORE NULLS ORDER BY time DESC,type DESC LIMIT 1)[SAFE_OFFSET(0)] AS last_type,
         ARRAY_AGG(vertical_scaling IGNORE NULLS ORDER BY time,vertical_scaling LIMIT 1)[SAFE_OFFSET(0)] AS scaling
  FROM events GROUP BY collection_id
), lifetimes AS (
  SELECT *,IF(last_type IN (4,5,6,7,8),last_event,trace_end) AS stop FROM jobs CROSS JOIN horizon
), measures AS (
  SELECT measure.dimension,measure.category FROM lifetimes CROSS JOIN UNNEST([
    STRUCT('vertical_scaling' AS dimension,CAST(COALESCE(scaling,0) AS STRING) AS category),
    STRUCT('duration_seconds',CASE WHEN stop-first_event < 100000000 THEN '[0,100)'
      WHEN stop-first_event <= 1000000000 THEN '[100,1000]'
      WHEN stop-first_event <= 86400000000 THEN '(1000,86400]' ELSE '>86400' END),
    STRUCT('whole_trace',CAST(first_event<=600000000 AND stop=trace_end AS STRING))]) AS measure
)
SELECT 'CELL' AS cell,dimension,category,COUNT(*) AS jobs,
  COUNT(*)/SUM(COUNT(*)) OVER(PARTITION BY dimension) AS share
FROM measures GROUP BY dimension,category ORDER BY dimension,category
