CREATE TEMP TABLE checked AS
WITH totals AS (
    SELECT collection_id,instance_index,window_id,sum(weight_us) AS duration,
           sum(weight_us) FILTER (WHERE request_cpu IS NULL) AS unknown_us,
           sum(weight_us) FILTER (WHERE request_cpu=0) AS zero_us,
           bool_and(on_machine) AS placed FROM pieces GROUP BY ALL
)
SELECT w.*,placed,coalesce(duration,0) AS split_us, coalesce(unknown_us,0) AS unknown_us,
       coalesce(zero_us,0) AS zero_us,
       CASE WHEN end_time=9223372036854775807 THEN 'sentinel_end'
            WHEN end_time IS NULL OR end_time<=start_time THEN 'nonpositive_or_null'
            WHEN overlap THEN 'overlap'
            WHEN end_time-start_time<>300000000 THEN 'wrong_duration'
            WHEN cpu IS NULL OR NOT isfinite(cpu) OR cpu<0 THEN 'invalid_cpu'
            WHEN NOT placed THEN 'outside_machine_episode'
            ELSE 'accepted' END AS disposition
FROM bounds w LEFT JOIN totals USING(collection_id,instance_index,window_id);

-- Every source window has one joined record, even when it has no valid pieces.
SELECT CASE WHEN EXISTS (
    SELECT collection_id,instance_index,window_id FROM windows
    EXCEPT ALL SELECT collection_id,instance_index,window_id FROM checked
) OR EXISTS (
    SELECT collection_id,instance_index,window_id FROM checked
    EXCEPT ALL SELECT collection_id,instance_index,window_id FROM windows
) THEN error('unexplained many-to-many expansion or lost source window') ELSE 1 END;

COPY (
    SELECT disposition, count(*) AS unique_windows,sum(copies) AS source_rows,sum(copies) FILTER (WHERE end_time IS NOT NULL) AS replay_rows,
           sum(copies-1) AS duplicate_rows,
           sum(CASE WHEN valid_bounds(start_time,end_time) THEN end_time-start_time ELSE 0 END) AS unique_us,sum(split_us) AS split_us,
           countif(split_us<>CASE WHEN valid_bounds(start_time,end_time) THEN end_time-start_time ELSE 0 END) AS conservation_errors,
           countif(split_us>0) AS positive_duration_windows,
           countif(split_us>0 AND state_time IS NOT NULL) AS asof_event_hits,
           countif(split_us>0 AND top_level AND effective_cpu>=0) AS known_at_start,
           countif(unknown_us>0) AS any_unknown_windows,
           countif(zero_us>0) AS any_zero_windows,
           sum(unknown_us) AS unknown_us,sum(zero_us) AS zero_us
    FROM checked GROUP BY disposition
) TO '__COUNTS__' (FORMAT parquet);

COPY (
    WITH running AS (
        SELECT collection_id,instance_index,day,
               sum(least(until_time,day_start(day+1))-greatest(time,day_start(day))) AS proxy_us
        FROM segments JOIN range(28) d(day) ON time<day_start(day+1) AND until_time>day_start(day)
        WHERE top_level AND active=1 GROUP BY ALL
    ), observed AS (
        SELECT collection_id,instance_index,day,sum(weight_us) AS observed_us,
               sum(cpu*weight_us/3600000000) AS cpu_hours
        FROM pieces JOIN checked USING(collection_id,instance_index,window_id)
        WHERE disposition='accepted' AND day<28 GROUP BY ALL
    )
    SELECT day,sum(coalesce(proxy_us,0)) AS running_us,sum(coalesce(observed_us,0)) AS observed_us,
           sum(coalesce(cpu_hours,0)) AS cpu_hours,
           countif(coalesce(observed_us,0)>coalesce(proxy_us,0)) AS coverage_errors
    FROM running FULL JOIN observed USING(collection_id,instance_index,day) GROUP BY day
) TO '__DAYS__' (FORMAT parquet);
