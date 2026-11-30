INSERT INTO starts
SELECT w,collection_id,count(*) AS tasks,
       count(*) FILTER (WHERE active=-1 OR coalesce(effective_cpu,-1)<0) AS missing,
       min(effective_cpu) FILTER (WHERE effective_cpu>=0) AS min_cpu,
       max(effective_cpu) FILTER (WHERE effective_cpu>=0) AS max_cpu,
       count(*) FILTER (WHERE active=1 AND effective_cpu=0) AS zero_tasks
FROM segments JOIN weeks ON time<=hi AND until_time>hi
WHERE active<>0 AND possible_top AND w IN (0,1)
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
