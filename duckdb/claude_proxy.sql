-- Claude Code API calls captured by scripts/claude_proxy_addon.py.
-- Usage: duckdb -init duckdb/claude_proxy.sql -c "from proxy_requests order by ts_start desc limit 5"
--
-- Grain: one row per HTTP request to /v1/messages* (retries included, each its own row).
-- To count usage, filter `ok` and deduplicate on response_id.
create or replace view proxy_requests as
select
    request_id,
    ts_start::timestamp as ts_start,
    ts_end::timestamp as ts_end,
    duration_ms,
    status,
    path,
    session_id,
    json_extract_string(request, '$.model') as model,
    json_array_length(json_extract(request, '$.messages')) as n_messages,
    json_array_length(json_extract(request, '$.tools')) as n_tools,
    length(coalesce(json_extract(request, '$.system')::varchar, '')) as system_chars,
    length(coalesce(json_extract(request, '$.tools')::varchar, '')) as tools_chars,
    json_extract_string(response, '$.usage.input_tokens')::bigint as input_tokens,
    json_extract_string(response, '$.usage.output_tokens')::bigint as output_tokens,
    json_extract_string(response, '$.usage.cache_creation_input_tokens')::bigint as cache_creation_tokens,
    json_extract_string(response, '$.usage.cache_read_input_tokens')::bigint as cache_read_tokens,
    json_extract_string(response, '$.stop_reason') as stop_reason,
    json_extract_string(response, '$.id') as response_id,
    -- error is set when the client disconnected mid-stream: the response is partial.
    (status = 200 and error is null and json_extract_string(response, '$.id') is not null) as ok,
    request_headers,
    request,
    response,
    error
from read_json(
    '~/.local/share/claude-proxy/*.jsonl',
    union_by_name = true,
    -- default is 16MB; requests carry the whole history
    maximum_object_size = 268435456,
    columns = {
        request_id: 'VARCHAR', ts_start: 'VARCHAR', ts_end: 'VARCHAR', duration_ms: 'BIGINT',
        status: 'BIGINT', path: 'VARCHAR', session_id: 'VARCHAR', request_headers: 'JSON',
        request: 'JSON', response: 'JSON', raw_sse: 'VARCHAR', error: 'VARCHAR'
    }
);

-- Example: per-day cache behaviour
--   select ts_start::date d, sum(cache_read_tokens) read, sum(cache_creation_tokens) created
--   from proxy_requests where ok group by d order by d;
--
-- Example: tool-level sizes (largest tool schemas)
--   select t->>'name' name, length(t::varchar) chars
--   from (select unnest(from_json(request->'tools', '["JSON"]')) t from proxy_requests where ok
--         qualify row_number() over (partition by session_id order by ts_start) = 1)
--   order by chars desc limit 20;
--
-- Example: plan versions written in a session, beside the request that produced each
--   select distinct on (b->'input'->>'file_path', b->'input'->>'content')
--     response_id, session_id, b->'input'->>'file_path' plan, b->'input'->>'content' body,
--     request->'system' system_prompt
--   from (select *, unnest(from_json(response->'content', '["JSON"]')) b from proxy_requests where ok)
--   where b->>'type' = 'tool_use' and b->>'name' in ('Write', 'Edit')
--     and b->'input'->>'file_path' like '%/.claude/plans/%.md'
--   order by ts_start;
