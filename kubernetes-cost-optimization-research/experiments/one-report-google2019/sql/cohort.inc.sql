-- Shared CTEs. All times in microseconds; right-open measurement intervals.
collections AS (
  SELECT collection_id, collection_type, time, type, user, collection_logical_name,
         parent_collection_id, vertical_scaling, alloc_collection_id
  FROM `google.com:google-cluster-data.clusterdata_2019_CELL.collection_events`
),
events AS (
  SELECT DISTINCT collection_id, instance_index, machine_id, time, type, missing_type,
         resource_request.cpus AS request_cpu
  FROM `google.com:google-cluster-data.clusterdata_2019_CELL.instance_events`
  WHERE collection_type = 0 AND time < 2419800000000
),
ticks AS (
  SELECT collection_id, instance_index, time,
         COUNT(*) > 1 OR COUNTIF(COALESCE(missing_type,0) != 0 OR type IS NULL) > 0 AS ambiguous,
         ANY_VALUE(machine_id) AS machine_id, ANY_VALUE(type) AS type,
         ANY_VALUE(request_cpu) AS request_cpu
  FROM events GROUP BY collection_id, instance_index, time
),
states AS (
  SELECT *, LEAD(time,1,2419800000000) OVER stream AS until_time,
    LAST_VALUE(IF(ambiguous OR request_cpu IS NOT NULL,
                  STRUCT(IF(ambiguous OR request_cpu < 0,NULL,request_cpu) AS cpu),NULL)
               IGNORE NULLS) OVER stream AS last_request,
    ambiguous OR (type IN (3,10) AND COALESCE(machine_id,0)=0) AS unknown_state,
    IF(NOT ambiguous AND type IN (3,10),machine_id,NULL) AS running_machine
  FROM ticks WINDOW stream AS (PARTITION BY collection_id,instance_index ORDER BY time)
),
-- Merge adjacent on-machine segments across in-place request updates.
boundaries AS (
  SELECT *, IF(running_machine = LAG(running_machine) OVER
      (PARTITION BY collection_id,instance_index ORDER BY time),0,1) AS new_episode FROM states
),
numbered AS (
  SELECT *, SUM(new_episode) OVER (PARTITION BY collection_id,instance_index ORDER BY time) AS episode
  FROM boundaries
),
episodes AS (
  SELECT collection_id,instance_index,running_machine AS machine_id,
         GREATEST(600000000,MIN(time)) AS lo, MAX(until_time) AS hi
  FROM numbered WHERE running_machine != 0
  GROUP BY collection_id,instance_index,machine_id,episode
),
raw_usage AS (
  SELECT DISTINCT collection_id,instance_index,machine_id,start_time,end_time,
         average_usage.cpus AS cpu,sample_rate
  FROM `google.com:google-cluster-data.clusterdata_2019_CELL.instance_usage`
  WHERE collection_type=0 AND start_time >= 600000000 AND start_time < 2419800000000
    AND end_time <= 2419800000000
),
weeks AS (
  SELECT w,600000000+w*604800000000 AS lo,600000000+(w+1)*604800000000 AS hi
  FROM UNNEST([0,1,2,3]) w
),
ordered_usage AS (
  SELECT *, MAX(end_time) OVER (stream ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prev_end,
         LEAD(start_time) OVER stream AS next_start
  FROM raw_usage JOIN weeks ON end_time > lo-300000000 AND end_time <= hi
  WHERE end_time > start_time
  WINDOW stream AS (PARTITION BY w,collection_id,instance_index ORDER BY start_time,end_time,machine_id,cpu,sample_rate)
),
valid_usage AS (
  SELECT u.* FROM ordered_usage u JOIN episodes e USING (collection_id,instance_index,machine_id)
  WHERE u.end_time > u.lo AND u.start_time >= e.lo AND u.end_time <= e.hi AND u.end_time-u.start_time=300000000
    AND (prev_end IS NULL OR prev_end <= start_time) AND (next_start IS NULL OR next_start >= end_time)
    AND cpu >= 0 AND NOT IS_INF(cpu) AND NOT IS_NAN(cpu)
),
running AS (
  SELECT w,collection_id,SUM(LEAST(e.hi,t.hi)-GREATEST(e.lo,t.lo)) AS running_us
  FROM episodes e JOIN weeks t ON e.hi>t.lo AND e.lo<t.hi GROUP BY w,collection_id
),
hourly AS (
  SELECT collection_id,instance_index,h,DIV(h,168) AS w,MAX(cpu) AS peak,
    SUM(LEAST(end_time,600000000+(h+1)*3600000000)-GREATEST(start_time,600000000+h*3600000000)) AS observed_us,
    SUM(cpu*(LEAST(end_time,600000000+(h+1)*3600000000)-GREATEST(start_time,600000000+h*3600000000))/3600000000) AS cpu_hours
  FROM valid_usage CROSS JOIN UNNEST(GENERATE_ARRAY(DIV(start_time-600000000,3600000000),
       DIV(end_time-600000001,3600000000))) h
  WHERE DIV(h,168)=w
  GROUP BY collection_id,instance_index,h
),
coverage AS (
  SELECT w,collection_id,SUM(observed_us) AS observed_us,SUM(cpu_hours) AS cpu_hours,
    COUNT(*) AS observed_instance_hours, COUNT(DISTINCT DIV(h,24)) AS days_seen,
    COUNTIF(peak=0) < CEIL(.95*COUNT(*)) AS positive_scale
  FROM hourly GROUP BY w,collection_id
),
weekly AS (
  SELECT r.*,c.* EXCEPT(w,collection_id), COALESCE(c.observed_us>=.9*r.running_us,FALSE) AS covered
  FROM running r LEFT JOIN coverage c USING(w,collection_id)
),
initial AS (
  SELECT w,s.collection_id,COUNTIF(unknown_state OR last_request.cpu IS NULL) AS missing_req,
         COUNT(DISTINCT last_request.cpu) AS different_req
  FROM states s JOIN weeks t ON s.time<=t.hi AND s.until_time>t.hi
  WHERE s.running_machine != 0 OR s.unknown_state GROUP BY w,s.collection_id
),
issuable AS (
  SELECT w,collection_id FROM weekly JOIN initial USING(w,collection_id)
  WHERE covered AND days_seen=7 AND positive_scale AND missing_req=0 AND different_req=1
),
cohort AS (
  -- Include candidates on first-issue history alone. Never condition donors on day-28 survival.
  SELECT DISTINCT collection_id FROM issuable WHERE w IN (0,1)
)
