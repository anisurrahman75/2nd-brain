WITH
-- INCLUDE cohort.inc.sql
SELECT 'CELL' AS cell,'usage' AS kind,collection_id,
  TO_JSON_STRING(STRUCT(instance_index,machine_id,start_time,end_time,cpu,sample_rate)) AS payload
FROM raw_usage JOIN cohort USING(collection_id)
UNION ALL
SELECT 'CELL','instance',collection_id,
  TO_JSON_STRING(STRUCT(instance_index,machine_id,time,type,missing_type,request_cpu))
FROM events JOIN cohort USING(collection_id)
UNION ALL
-- Include metadata for intervening relatives even if those jobs never received schedules.
SELECT 'CELL','collection',collection_id,
  TO_JSON_STRING(STRUCT(time,user,collection_logical_name,parent_collection_id,vertical_scaling,alloc_collection_id))
FROM collections WHERE collection_type=0 AND time < 2419800000000
