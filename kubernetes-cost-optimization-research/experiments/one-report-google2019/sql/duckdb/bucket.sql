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
       max(machine_id) FILTER (WHERE type IN (0,3,10)) AS machine
FROM part GROUP BY collection_id, instance_index, time;

-- The event gives the running state. For CPU, NULL skips a non-transition and -1
-- invalidates a request; it cannot be filled by an older request after restart.
CREATE TEMP TABLE segments AS
SELECT collection_id, instance_index, time,
       lead(time,1,day_start(28)) OVER stream AS until_time,
       lead(flag=2 AND kind BETWEEN 4 AND 8,1,false) OVER stream AS upper_bound_end,
       CASE WHEN conflict OR kind IS NULL OR flag IN (1,4,5) THEN -1
            WHEN time=0 AND (submitted OR kind=3) THEN 1
            WHEN kind IN (3,10) THEN CASE WHEN machine<>0 THEN 1 ELSE -1 END
            ELSE 0 END AS active,
       last_value(CASE
           WHEN conflict OR kind IS NULL OR flag IN (1,3,4,5) THEN -1.0
           WHEN cpu IS NOT NULL
               THEN CASE WHEN isfinite(cpu) AND cpu>=0 THEN cpu ELSE -1.0 END
           WHEN submitted THEN -1.0 END IGNORE NULLS) OVER stream AS effective_cpu,
       top_level
FROM ticks WINDOW stream AS (PARTITION BY collection_id,instance_index ORDER BY time);
DROP TABLE ticks;

INSERT INTO starts
SELECT w,collection_id,count(*) AS tasks,
       count(*) FILTER (WHERE active=-1 OR coalesce(effective_cpu,-1)<0) AS missing,
       min(effective_cpu) FILTER (WHERE effective_cpu>=0) AS min_cpu,
       max(effective_cpu) FILTER (WHERE effective_cpu>=0) AS max_cpu,
       count(*) FILTER (WHERE active=1 AND effective_cpu=0) AS zero_tasks
FROM segments JOIN weeks ON time<=hi AND until_time>hi
WHERE active<>0 AND top_level AND w IN (0,1)
GROUP BY w,collection_id;

-- Count the union of hours per instance without exploding to one row/hour.
-- Disjoint intervals can share just their boundary hour, even across a gap.
INSERT INTO exposure
WITH clips AS (
    SELECT w, collection_id, instance_index, upper_bound_end, greatest(time,lo) AS t0,
           least(until_time,hi) AS t1
    FROM segments JOIN weeks ON time<hi AND until_time>lo
    WHERE active=1 AND top_level AND time<until_time
), hours AS (
    SELECT *,hour_index(t0) AS h0,hour_index(t1-1) AS h1,
           lag(hour_index(t1-1)) OVER
               (PARTITION BY collection_id,instance_index,w ORDER BY t0) AS prev_h1
    FROM clips
)
SELECT w,collection_id,sum(t1-t0),sum(h1-h0+1-(h0 IS NOT DISTINCT FROM prev_h1)::INT),
       bit_or((1 << ((h1//24)%7+1)::INT) - (1 << ((h0//24)%7)::INT)),
       sum(CASE WHEN upper_bound_end THEN t1-t0 ELSE 0 END)
FROM hours GROUP BY w,collection_id;
DROP TABLE segments;
