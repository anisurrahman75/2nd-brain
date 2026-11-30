-- Bucket complete instance histories so a window never sorts a whole cell.
SET partitioned_write_flush_threshold=16384;
COPY (
    SELECT collection_id, instance_index, time,
           type::TINYINT AS type, missing_type::TINYINT AS missing_type,
           machine_id, __REQUEST_COLUMN__ AS request_cpus, alloc_collection_id,
           hash(collection_id, instance_index) % 64 AS bucket
    FROM read_parquet(getvariable('instances'))
    WHERE collection_type = 0 AND time BETWEEN 0 AND 2419800000000
) TO '__BUCKETS__' (FORMAT parquet, PARTITION_BY (bucket), COMPRESSION snappy, ROW_GROUP_SIZE 16384);
