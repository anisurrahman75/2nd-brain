CREATE TEMP MACRO origin_us() AS 600000000::BIGINT;
CREATE TEMP MACRO hour_us() AS 3600000000::BIGINT;
CREATE TEMP MACRO hour_index(t) AS ((t-origin_us()) // hour_us());
CREATE TEMP MACRO day_start(d) AS (origin_us()+d*24*hour_us());
CREATE TEMP MACRO local_clock(t, zone) AS timezone(zone,
    make_timestamptz(1556694000000000::BIGINT + (t-origin_us())));
CREATE TEMP TABLE weeks AS SELECT w, day_start(w*7) lo, day_start((w+1)*7) hi FROM range(4) r(w);
CREATE TEMP MACRO segment_stop() AS day_start(28);
