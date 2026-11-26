-- Include five minutes beyond day 28 to validate final straddlers and overlaps.
-- Export the input population before eligibility or deduplication.
SELECT 'CELL' AS cell,'usage' AS kind,collection_id,
  TO_JSON_STRING(STRUCT(instance_index,machine_id,start_time,end_time,average_usage.cpus AS cpu,sample_rate)) AS payload
FROM `google.com:google-cluster-data.clusterdata_2019_CELL.instance_usage`
WHERE collection_type=0 AND start_time>=600000000 AND start_time<2420100000000
UNION ALL
SELECT 'CELL','instance',collection_id,
  TO_JSON_STRING(STRUCT(instance_index,machine_id,time,type,missing_type,resource_request.cpus AS request_cpu))
FROM `google.com:google-cluster-data.clusterdata_2019_CELL.instance_events`
WHERE collection_type=0 AND time<2420100000000
UNION ALL
-- Include metadata for intervening relatives even if those jobs never received schedules.
SELECT 'CELL','collection',collection_id,
  TO_JSON_STRING(STRUCT(time,user,collection_logical_name,parent_collection_id,vertical_scaling,alloc_collection_id))
FROM `google.com:google-cluster-data.clusterdata_2019_CELL.collection_events` WHERE collection_type=0 AND time < 2419800000000
