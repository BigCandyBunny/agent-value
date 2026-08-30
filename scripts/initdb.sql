-- Runs once on a fresh Postgres volume (docker-entrypoint-initdb.d).
-- Tests get their own database so a pytest run can never corrupt the demo
-- data — the root cause of three "no telemetry" incidents on 2026-08-30.
CREATE DATABASE agent_value_test OWNER agent;
