CREATE TEMP MACRO valid_bounds(s,e) AS (e>s AND e<9223372036854775807);
-- A unique measurement keeps its source bounds and multiplicity for replay.
CREATE TEMP TABLE windows AS
WITH copies AS (
    SELECT collection_id,instance_index,machine_id,start_time,end_time,cpu,sample_rate,
           count(*) AS copies /* optional memory aggregate */ FROM usage GROUP BY ALL
), ordered AS (
    SELECT *, max(end_time) FILTER (WHERE valid_bounds(start_time,end_time)) OVER
              (stream ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prev_end,
           min(start_time) FILTER (WHERE valid_bounds(start_time,end_time)) OVER
              (stream ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS next_start,
           row_number() OVER stream AS window_id
    FROM copies WINDOW stream AS (PARTITION BY collection_id,instance_index
              ORDER BY start_time,end_time,machine_id,cpu,sample_rate)
)
SELECT * EXCLUDE(prev_end,next_start),
       coalesce(prev_end>start_time,false) OR coalesce(next_start<end_time,false) AS overlap
FROM ordered;

-- Start with the state already in force (including no preceding event), then
-- add the segments beginning strictly inside the original right-open window.
CREATE TEMP TABLE bounds AS
SELECT w.*, s.time AS state_time, s.until_time, s.machine, s.active, s.effective_cpu, s.top_level
FROM windows w ASOF LEFT JOIN segments s ON w.collection_id=s.collection_id
 AND w.instance_index=s.instance_index AND w.start_time>=s.time;

CREATE TEMP TABLE pieces AS
WITH initial_piece AS (
    SELECT collection_id,instance_index,window_id,start_time AS lo,
           least(end_time,until_time) AS hi, machine_id,machine,active,effective_cpu,top_level
    FROM bounds WHERE valid_bounds(start_time,end_time) AND state_time IS NOT NULL
), crossing AS (
    SELECT * FROM bounds WHERE valid_bounds(start_time,end_time) AND (state_time IS NULL OR until_time<end_time)
), later AS (
    SELECT w.collection_id,w.instance_index,w.window_id,s.time AS lo,least(w.end_time,s.until_time) AS hi,
           w.machine_id,s.machine,s.active,s.effective_cpu,s.top_level
    FROM crossing w JOIN segments s ON w.collection_id=s.collection_id AND w.instance_index=s.instance_index
         AND s.time>w.start_time AND s.time<w.end_time
), prefix AS (
    SELECT w.collection_id,w.instance_index,w.window_id,w.start_time AS lo,
           coalesce(min(l.lo),w.end_time) AS hi,w.machine_id,NULL AS machine,NULL AS active,
           NULL AS effective_cpu,false AS top_level
    FROM crossing w LEFT JOIN later l USING(collection_id,instance_index,window_id)
    WHERE w.state_time IS NULL GROUP BY w.collection_id,w.instance_index,w.window_id,w.start_time,w.end_time,w.machine_id
), joined AS (
    FROM initial_piece UNION ALL FROM later UNION ALL FROM prefix
)
SELECT collection_id,instance_index,window_id,d.day,
       greatest(lo,day_start(d.day)) AS piece_start, least(hi,day_start(d.day+1)) AS piece_end,
       piece_end-piece_start AS weight_us,
       CASE WHEN top_level AND effective_cpu>=0 THEN effective_cpu END AS request_cpu,
       coalesce(top_level AND active=1 AND machine=machine_id AND machine<>0,false) AS on_machine
FROM joined CROSS JOIN LATERAL range(hour_index(lo)//24,hour_index(hi-1)//24+1) d(day)
WHERE hi>lo;
