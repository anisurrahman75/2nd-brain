-- Exact duplicates have one interpretation. At t=0 a compatible bundle of
-- SUBMIT/QUEUE/ENABLE/SCHEDULE describes pre-trace state. Other ties are unknown.
CREATE TEMP TABLE ticks AS
SELECT collection_id, instance_index, time, max(type) AS kind,
       max(request_cpus) FILTER (WHERE type IN (0,3,9,10)) AS cpu,
       coalesce(max(missing_type),0) AS flag, bool_or(type=0) AS submitted,
       (min(type) IS DISTINCT FROM max(type) OR count(type) BETWEEN 1 AND count(*)-1
        OR min(machine_id) IS DISTINCT FROM max(machine_id) OR count(machine_id) BETWEEN 1 AND count(*)-1
        OR min(request_cpus) IS DISTINCT FROM max(request_cpus) OR count(request_cpus) BETWEEN 1 AND count(*)-1
        OR min(coalesce(missing_type,0))<>max(coalesce(missing_type,0))
        OR min(coalesce(alloc_collection_id,-1))<>max(coalesce(alloc_collection_id,-1)))
         AND NOT (time=0 AND min(type)>=0 AND max(type)<=3
                  AND min(machine_id) IS NOT DISTINCT FROM max(machine_id)
                  AND min(request_cpus) IS NOT DISTINCT FROM max(request_cpus)
                  AND min(coalesce(alloc_collection_id,-1))=max(coalesce(alloc_collection_id,-1))
                  AND min(coalesce(missing_type,0))=max(coalesce(missing_type,0))
                  AND count(type)=count(*)) AS conflict,
       bool_and(coalesce(alloc_collection_id=0,false)) AS top_level,
       bool_or(alloc_collection_id IS NULL OR alloc_collection_id=0) AS possible_top,
       max(machine_id) FILTER (WHERE type IN (0,3,10)) AS machine
FROM part GROUP BY collection_id, instance_index, time;

-- The event gives the running state. For CPU, NULL skips a non-transition and -1
-- invalidates a request; it cannot be filled by an older request after restart.
CREATE TEMP TABLE segments AS
SELECT collection_id, instance_index, time,
       lead(time,1,segment_stop()) OVER stream AS until_time,
       lead(flag=2 AND kind BETWEEN 4 AND 8,1,false) OVER stream AS upper_bound_end,
       CASE WHEN conflict OR kind IS NULL OR flag IN (1,4,5) THEN -1
            WHEN possible_top AND NOT top_level AND (kind IN (3,10) OR time=0 AND submitted) THEN -1
            WHEN time=0 AND (submitted OR kind=3) THEN 1
            WHEN kind IN (3,10) THEN CASE WHEN machine<>0 THEN 1 ELSE -1 END
            ELSE 0 END AS active,
       last_value(CASE
           WHEN NOT top_level OR conflict OR kind IS NULL OR flag IN (1,3,4,5) THEN -1.0
           WHEN cpu IS NOT NULL
               THEN CASE WHEN isfinite(cpu) AND cpu>=0 THEN cpu ELSE -1.0 END
           WHEN submitted THEN -1.0 END IGNORE NULLS) OVER stream AS effective_cpu,
       machine, top_level, possible_top
FROM ticks WINDOW stream AS (PARTITION BY collection_id,instance_index ORDER BY time);
DROP TABLE ticks;
