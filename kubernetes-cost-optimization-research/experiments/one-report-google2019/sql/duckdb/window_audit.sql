-- Check adjacency inside each accepted window as well as total weight.
-- A constant window mean must give the same CPU integral after each split.
WITH ordered AS (
    SELECT *,lag(piece_end) OVER (
        PARTITION BY collection_id,instance_index,start_time,end_time ORDER BY piece_start
    ) AS previous_end
    FROM read_parquet(getvariable('pieces')) WHERE disposition='accepted'
), integrals AS (
    SELECT collection_id,instance_index,start_time,end_time,cpu,
           min(piece_start)=start_time AND max(piece_end)=end_time
               AND bool_and(previous_end IS NULL OR previous_end=piece_start) AS contiguous,
           sum(weight_us) AS duration,sum(cpu*weight_us) AS integral
    FROM ordered GROUP BY collection_id,instance_index,start_time,end_time,cpu
)
SELECT (SELECT count(DISTINCT (collection_id,instance_index)) FROM read_parquet(getvariable('pieces'))
        WHERE request_cpu=0) AS tasks_with_zero_request,
       count(*) AS accepted_windows,
       countif(NOT contiguous OR duration<>end_time-start_time) AS partition_errors,
       sum(cpu*(end_time-start_time)/3600000000) AS source_cpu_hours,
       sum(integral/3600000000) AS piece_cpu_hours,
       countif(abs(integral-cpu*(end_time-start_time)) >
               1e-12*greatest(1,abs(cpu*(end_time-start_time)))) AS cpu_integral_errors
FROM integrals
