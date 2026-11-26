-- Cell a is the reproduction population. Compare its counts with van Loo et al.
-- §4.1 and §4.2 (https://arxiv.org/pdf/2205.11582). The paper gives no dataset suffix.
-- The v3 manual defines time 0 as pre-trace state and the May 1 origin as 600 s:
-- https://drive.google.com/file/d/10r6cnJ5cJ89fPWCgj7j4LtLBqYN9RiI9/view
-- Borg: the Next Generation, Table 1, gives 31 days for the May 2019 trace:
-- https://storage.googleapis.com/gweb-research2023-media/pubtools/5532.pdf
WITH bounds AS (
  SELECT 600000000 AS origin, 600000000 + 31 * 86400000000 AS observation_end
), events AS (
  SELECT collection_id, time, type, vertical_scaling, origin, observation_end
  FROM `google.com:google-cluster-data.clusterdata_2019_a.collection_events` CROSS JOIN bounds
  WHERE collection_type = 0 AND (time = 0 OR time BETWEEN origin AND observation_end)
), ranked AS (
  SELECT *, MAX(time) OVER () AS max_event,
    MIN(time) OVER (PARTITION BY collection_id) AS first_event,
    FIRST_VALUE(vertical_scaling) OVER (PARTITION BY collection_id
      ORDER BY vertical_scaling IS NULL, time, vertical_scaling) AS scaling,
    -- At tied final timestamps prefer a recorded end over an update.
    ROW_NUMBER() OVER (PARTITION BY collection_id
      ORDER BY time DESC, CASE WHEN type IN (5,6,7,8) THEN 1 ELSE 0 END DESC, type DESC) AS last_row
  FROM events
), jobs AS (
  -- Final FAIL, FINISH, KILL, or LOST closes the job at its recorded time
  -- (LOST is a proxy). EVICT allows rescheduling. Other final states are
  -- right-censored. Clip pre-trace time to origin under both conventions.
  SELECT CASE WHEN first_event = 0 THEN origin ELSE first_event END AS start_time,
    CASE WHEN type IN (5,6,7,8) THEN time END AS terminal_time,
    COALESCE(scaling,0) AS scaling, origin, observation_end, max_event
  FROM ranked WHERE last_row = 1 AND (time > 0 OR type NOT IN (5,6,7,8) OR type IS NULL)
), lifetimes AS (
  SELECT *, CASE WHEN convention = 'documented' THEN observation_end
                 ELSE max_event END AS endpoint
  FROM jobs CROSS JOIN (SELECT 'documented' AS convention UNION ALL SELECT 'max_event')
), measures AS (
  SELECT convention, dimension, CASE dimension
    WHEN 'vertical_scaling' THEN CAST(scaling AS STRING)
    WHEN 'whole_trace' THEN CASE WHEN start_time = origin AND COALESCE(terminal_time,endpoint) = endpoint
                                 THEN 'true' ELSE 'false' END
    WHEN 'duration_seconds' THEN CASE
      WHEN COALESCE(terminal_time,endpoint)-start_time < 100000000 THEN '[0,100)'
      WHEN COALESCE(terminal_time,endpoint)-start_time <= 1000000000 THEN '[100,1000]'
      WHEN COALESCE(terminal_time,endpoint)-start_time <= 86400000000 THEN '(1000,86400]'
      ELSE '>86400' END
    END AS category
  FROM lifetimes CROSS JOIN (SELECT 'vertical_scaling' AS dimension
    UNION ALL SELECT 'whole_trace' UNION ALL SELECT 'duration_seconds')
), counts AS (
  SELECT dimension, category,
    SUM(CASE WHEN convention = 'documented' THEN 1 ELSE 0 END) AS jobs,
    SUM(CASE WHEN convention = 'max_event' THEN 1 ELSE 0 END) AS max_event_jobs
  FROM measures GROUP BY dimension, category
)
SELECT 'a' AS cell, dimension, category, jobs, 1.0 * jobs / SUM(jobs) OVER (PARTITION BY dimension) AS share,
  max_event_jobs, jobs - max_event_jobs AS jobs_difference
FROM counts ORDER BY dimension, category
