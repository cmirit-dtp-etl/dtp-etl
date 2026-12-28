-- ----------------------------
-- sync_journal — журнал импортов
-- ----------------------------
CREATE TABLE IF NOT EXISTS "public"."sync_journal" (
    "id"           bigserial PRIMARY KEY,
    "started_at"   timestamptz NOT NULL DEFAULT now(),
    "finished_at"  timestamptz,
    "status"       text NOT NULL
                   CHECK ("status" IN ('running', 'success', 'partial', 'failed')),
    "date_from"    date,
    "date_to"      date,
    "ranges_count" int,
    "processed"    int,
    "error"        text,
    "duration_ms"  int
);