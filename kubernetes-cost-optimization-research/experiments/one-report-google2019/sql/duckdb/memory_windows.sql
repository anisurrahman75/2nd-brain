-- A scheduling transition starts a new episode even on the same machine.
-- Running updates on the same placement preserve its original start.
CREATE TEMP TABLE original_episodes AS WITH transitions AS (
    SELECT collection_id,instance_index,time,min(type) AS kind,
        count(DISTINCT type)=1 AND count(type)=count(*) AND
        count(DISTINCT coalesce(missing_type,0))=1 AND max(coalesce(missing_type,0))=0
        AND count(DISTINCT coalesce(machine_id,-1))=1
        AND bool_and(coalesce(alloc_collection_id=0,false)) AS known,
        max(machine_id) AS event_machine
    FROM part GROUP BY ALL
), states AS (
    SELECT s.*,t.kind,t.known,t.event_machine,
        lag(active=1 AND top_level,1,false) OVER stream AS was_running,
        lag(machine) OVER stream AS old_machine
    FROM segments s JOIN transitions t USING(collection_id,instance_index,time)
    WINDOW stream AS (PARTITION BY collection_id,instance_index ORDER BY time)
), marked AS (
    SELECT *,last_value(CASE WHEN active=1 AND top_level AND
        (NOT was_running OR machine IS DISTINCT FROM old_machine OR kind=3)
        THEN time END IGNORE NULLS) OVER stream AS episode_start,
        lead(time) OVER stream AS next_time,lead(kind) OVER stream AS next_kind,
        lead(known AND active=0) OVER stream AS next_known,
        lead(event_machine) OVER stream AS next_machine
    FROM states WINDOW stream AS (PARTITION BY collection_id,instance_index ORDER BY time)
)
SELECT collection_id,instance_index,machine,episode_start,last(next_time ORDER BY time) AS episode_end,
        last(next_time ORDER BY time) terminal_time,last(next_kind ORDER BY time) terminal_type,
        last(next_known AND (next_machine IS NULL OR next_machine=0 OR next_machine=machine)
             ORDER BY time) AS terminal_known, last(next_machine ORDER BY time) AS terminal_machine
FROM marked WHERE active=1 AND top_level GROUP BY ALL;

COPY original_episodes TO '__EPISODES__' (FORMAT parquet, COMPRESSION zstd);
COPY (WITH ancillary AS (
    SELECT collection_id,instance_index,machine_id,start_time,end_time,
        CASE WHEN count(assigned_memory)=count(*) AND min(assigned_memory)=max(assigned_memory)
             THEN min(assigned_memory) END AS assigned_memory,
        CASE WHEN count(page_cache_memory)=count(*) AND min(page_cache_memory)=max(page_cache_memory)
             THEN min(page_cache_memory) END AS page_cache_memory
    FROM usage GROUP BY ALL
)
SELECT w.collection_id,w.instance_index,w.machine_id,w.start_time,w.end_time,w.cpu AS peak,
       a.assigned_memory,a.page_cache_memory,e.episode_start,e.episode_end,e.terminal_time,
       e.terminal_type,e.terminal_known
FROM checked w JOIN ancillary a USING(collection_id,instance_index,machine_id,start_time,end_time)
LEFT JOIN original_episodes e ON e.collection_id=w.collection_id AND e.instance_index=w.instance_index
    AND e.machine=w.machine_id AND w.start_time>=e.episode_start AND (e.episode_end IS NULL OR w.start_time<e.episode_end)
WHERE w.disposition='accepted') TO '__WINDOWS__' (FORMAT parquet, COMPRESSION zstd);
