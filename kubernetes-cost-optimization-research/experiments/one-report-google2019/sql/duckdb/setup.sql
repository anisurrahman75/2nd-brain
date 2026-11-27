CREATE TABLE starts(w INTEGER, collection_id BIGINT, tasks BIGINT, missing BIGINT,
                    min_cpu DOUBLE, max_cpu DOUBLE, zero_tasks BIGINT);
CREATE TABLE exposure(w INTEGER, collection_id BIGINT, running_us HUGEINT,
                      instance_hours BIGINT, day_mask INTEGER, upper_end_us HUGEINT);
CREATE TABLE flags AS SELECT coalesce(missing_type,0) flag, count(*) n,
       count(*) FILTER (WHERE alloc_collection_id=0) AS top_rows,
       count(*) FILTER (WHERE alloc_collection_id=0 AND type IN (0,3,9,10)) AS request_rows,
       count(*) FILTER (WHERE missing_type=2 AND type BETWEEN 4 AND 8) AS upper_ends
FROM read_parquet(getvariable('instances'))
WHERE collection_type=0 AND time BETWEEN 0 AND 2419800000000 GROUP BY 1;
