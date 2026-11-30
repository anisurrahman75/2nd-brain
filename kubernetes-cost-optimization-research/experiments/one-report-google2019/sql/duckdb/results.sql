CREATE TEMP VIEW collections AS FROM read_parquet(getvariable('collections'));
CREATE TEMP TABLE bounds AS
SELECT collection_type,collection_id,min(time) first_event,
       min(greatest(time,origin_us())) FILTER (WHERE time>0 AND time<9223372036854775807) span_start,
       max(time) FILTER (WHERE time>0 AND time<9223372036854775807) span_end,
       first(type ORDER BY time DESC,type DESC) FILTER (WHERE type IS NOT NULL) last_type
FROM collections GROUP BY ALL;
CREATE TEMP TABLE initial AS
SELECT w,collection_id,sum(missing) missing_req,
       min(min_cpu) IS DISTINCT FROM max(max_cpu) heterogeneous,
       min(min_cpu) common_cpu,sum(zero_tasks) zeros
FROM starts GROUP BY ALL;
CREATE TEMP TABLE weekly AS
SELECT w,collection_id,sum(running_us) running_us,sum(instance_hours) instance_hours,
       sum(upper_end_us) upper_end_us,bit_or(day_mask)=127 full_history FROM exposure GROUP BY ALL;
CREATE TEMP TABLE issuable AS
SELECT w,collection_id FROM weekly JOIN initial USING(w,collection_id)
WHERE full_history AND missing_req=0 AND NOT heterogeneous AND common_cpu IS NOT NULL;
CREATE TEMP TABLE candidates AS
SELECT DISTINCT collection_id FROM issuable WHERE w=1 OR (w=0 AND getvariable('cell') IN ('a','b','c'));
CREATE TEMP TABLE reports AS
SELECT i.collection_id,h.full_history next_history FROM issuable i JOIN weekly h USING(collection_id)
WHERE i.w=1 AND h.w=2;
CREATE TEMP TABLE meta AS
SELECT collection_id,
       count(DISTINCT usr)=1 AND count(DISTINCT logical)=1
       AND count(DISTINCT nullif(parent_collection_id,0))<=1
       AND bool_or(usr IS NOT NULL AND logical IS NOT NULL) identifiable,
       max(usr) usr,max(logical) logical
FROM keys SEMI JOIN reports USING(collection_id) GROUP BY collection_id;
CREATE TEMP TABLE strata AS
SELECT collection_id,
       first(vertical_scaling ORDER BY time DESC,vertical_scaling) FILTER (WHERE vertical_scaling IS NOT NULL) scaling,
       count(DISTINCT coalesce(vertical_scaling,0))>1 changed,
       first(priority ORDER BY time DESC, priority) FILTER (WHERE priority IS NOT NULL) priority
FROM collections SEMI JOIN reports USING(collection_id)
WHERE collection_type=0 AND time<=day_start(21) GROUP BY collection_id;
CREATE TEMP TABLE donors AS
SELECT r.*,coalesce(m.identifiable,false) identifiable,usr,logical,
       coalesce(f.family,r.collection_id) AS family,coalesce(scaling,0) scaling,coalesce(changed,false) changed,
       CASE WHEN priority<100 THEN 'lt100' WHEN priority<=115 THEN '100_115'
            WHEN priority<=119 THEN '116_119' WHEN priority<=359 THEN '120_359'
            WHEN priority>=360 THEN 'ge360' ELSE 'unknown' END priority_band
FROM reports r LEFT JOIN meta m USING(collection_id) LEFT JOIN families f USING(collection_id)
LEFT JOIN strata s USING(collection_id);
CREATE TEMP TABLE support AS
SELECT *,CASE WHEN identifiable THEN countif(identifiable) OVER ()-
       countif(identifiable) OVER (PARTITION BY family) ELSE 0 END unrelated,
       CASE WHEN identifiable THEN countif(identifiable) OVER (PARTITION BY usr,logical)-1 ELSE 0 END related
FROM donors;

-- Store the denominator beside every meaningful share. Exposure and per-target
-- donor counts have units of their own.
CREATE TEMP TABLE metrics(stage VARCHAR, count DOUBLE, denominator BIGINT);
SET VARIABLE jobs=(SELECT count(*) FROM bounds WHERE collection_type=0);
SET VARIABLE reports=(SELECT count(*) FROM reports);
SET VARIABLE active=(SELECT count(*) FROM initial WHERE w=1);
INSERT INTO metrics
SELECT 'collection_type_'||coalesce(collection_type::VARCHAR,'unknown'),count(*),(SELECT count(*) FROM bounds)
FROM bounds GROUP BY collection_type
UNION ALL SELECT 'observed_event_span_ge28d',countif(span_end-span_start>=28*24*hour_us()),getvariable('jobs') FROM bounds WHERE collection_type=0
UNION ALL SELECT 'left_censored_jobs',countif(first_event=0),getvariable('jobs') FROM bounds WHERE collection_type=0
UNION ALL SELECT 'right_censored_jobs',countif(last_type NOT IN (4,5,6,7,8)),getvariable('jobs') FROM bounds WHERE collection_type=0
UNION ALL SELECT 'day14_jobs_inside_alloc',count(DISTINCT collection_id),getvariable('jobs') FROM collections WHERE collection_type=0 AND time<=day_start(14) AND alloc_collection_id<>0
UNION ALL SELECT 'day14_unknown_active_request',countif(missing_req>0),getvariable('active') FROM initial WHERE w=1
UNION ALL SELECT 'day14_heterogeneous_active_request',countif(heterogeneous),getvariable('active') FROM initial WHERE w=1
UNION ALL SELECT 'day14_known_common_request',countif(missing_req=0 AND NOT heterogeneous AND common_cpu IS NOT NULL),getvariable('active') FROM initial WHERE w=1
UNION ALL SELECT 'day7_zero_request_tasks',coalesce(sum(zeros),0),(SELECT sum(tasks) FROM starts WHERE w=0) FROM initial WHERE w=0
UNION ALL SELECT 'day14_zero_request_tasks',coalesce(sum(zeros),0),(SELECT sum(tasks) FROM starts WHERE w=1) FROM initial WHERE w=1
UNION ALL SELECT 'proxy_day14_issuable',count(*),getvariable('jobs') FROM issuable WHERE w=1
UNION ALL SELECT 'proxy_day7_issuable',count(*),getvariable('jobs') FROM issuable WHERE w=0
UNION ALL SELECT 'proxy_download_candidates',count(*),getvariable('jobs') FROM candidates
UNION ALL SELECT 'candidate_instance_events_rows',count(c.collection_id),count(*)
FROM read_parquet(getvariable('instances')) e LEFT JOIN candidates c USING(collection_id)
WHERE getvariable('cell')='a' HAVING getvariable('cell')='a'
UNION ALL SELECT 'proxy_day21_closed_reports',count(*),(SELECT count(*) FROM issuable WHERE w=1) FROM donors
UNION ALL SELECT 'proxy_day21_independent_known_families',count(DISTINCT family) FILTER (WHERE identifiable),NULL FROM donors
UNION ALL SELECT 'proxy_day21_unknown_family_jobs',countif(NOT identifiable),getvariable('reports') FROM donors
UNION ALL SELECT 'proxy_day21_related_supported',countif(related>0),getvariable('reports') FROM support
UNION ALL SELECT 'proxy_day21_unrelated_supported',countif(unrelated>0),getvariable('reports') FROM support
UNION ALL SELECT 'proxy_day21_vertical_'||v,count(d.collection_id),getvariable('reports') FROM range(4) r(v) LEFT JOIN donors d ON d.scaling=v GROUP BY v
UNION ALL SELECT 'proxy_day21_vertical_changed',countif(changed),getvariable('reports') FROM donors
UNION ALL SELECT 'proxy_day21_priority_'||p,count(d.collection_id),getvariable('reports') FROM unnest(['lt100','100_115','116_119','120_359','ge360','unknown']) t(p) LEFT JOIN donors d ON priority_band=p GROUP BY p
UNION ALL SELECT 'proxy_day21_target_'||collection_id||'_unrelated',unrelated,NULL FROM support
UNION ALL SELECT 'proxy_day21_target_'||collection_id||'_related',related,NULL FROM support
UNION ALL SELECT 'proxy_day21_target_'||collection_id||'_update',next_history::INT,NULL FROM support
UNION ALL SELECT 'proxy_type2_end_instance_time_week_'||w,sum(upper_end_us)/hour_us(),NULL FROM weekly GROUP BY w
UNION ALL SELECT 'proxy_observed_instance_hours_week_'||w,sum(instance_hours),NULL FROM weekly GROUP BY w
UNION ALL SELECT 'proxy_observed_instance_time_week_'||w,sum(running_us)/hour_us(),NULL FROM weekly GROUP BY w
UNION ALL SELECT 'observed_cpu_unit_hours_week_'||w,NULL,NULL FROM weeks
UNION ALL SELECT 'proxy_eligible_days7_28',count(*),getvariable('reports') FROM reports JOIN weekly USING(collection_id) WHERE next_history AND w=3
UNION ALL SELECT 'event_missing_type_'||f,coalesce(n,0),(SELECT sum(n) FROM flags) FROM range(6) r(f) LEFT JOIN flags ON flag=f
UNION ALL SELECT 'request_events_excluded_missing_type_'||f,coalesce(request_rows,0),(SELECT sum(request_rows) FROM flags)
FROM unnest([1,3,4,5]) v(f) LEFT JOIN flags ON flag=f
UNION ALL SELECT 'event_upper_bound_ends',sum(upper_ends),sum(n) FROM flags
UNION ALL SELECT 'event_excluded_alloc_or_unknown',sum(n-top_rows),sum(n) FROM flags;
UPDATE metrics SET count=0 WHERE count IS NULL AND stage NOT LIKE 'observed_cpu_unit_hours_week_%';
COPY (SELECT getvariable('cell') AS cell,stage,count,denominator,count/nullif(denominator,0) AS share
      FROM metrics ORDER BY stage) TO '__FUNNEL__' (HEADER, FORMAT csv);
COPY (SELECT collection_id FROM candidates ORDER BY collection_id) TO '__CANDIDATES__' (FORMAT parquet);
