"""Postgres schema and connection for the chassis.

Author: Leif Naess
"""

import psycopg

_DDL = """
CREATE TABLE IF NOT EXISTS assets (
    asset_id            text PRIMARY KEY,
    baseline_vib_rms    double precision NOT NULL,
    baseline_temp_c     double precision NOT NULL,
    fault               text NOT NULL DEFAULT 'none',
    fault_severity      double precision NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS telemetry (
    asset_id    text NOT NULL REFERENCES assets(asset_id),
    hour        double precision NOT NULL,
    vib_rms     double precision NOT NULL,
    temp_c      double precision NOT NULL,
    PRIMARY KEY (asset_id, hour)
);

CREATE TABLE IF NOT EXISTS drafts (
    draft_id    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    asset_id    text NOT NULL REFERENCES assets(asset_id),
    payload     jsonb NOT NULL,
    provenance  jsonb NOT NULL DEFAULT '{}'::jsonb,
    status      text NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'approved', 'rejected')),
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS decisions (
    decision_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    draft_id    uuid NOT NULL UNIQUE REFERENCES drafts(draft_id),
    action      text NOT NULL CHECK (action IN ('approved', 'rejected')),
    actor       text NOT NULL,
    decided_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit_log (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type  text NOT NULL,
    ref_id      text,
    detail      jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS agent_steps (
    id                      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    draft_id                uuid REFERENCES drafts(draft_id),
    model                   text NOT NULL,
    input_tokens            integer NOT NULL,
    output_tokens           integer NOT NULL,
    cache_read_tokens       integer NOT NULL DEFAULT 0,
    cost_nok                numeric(12, 4) NOT NULL,
    created_at              timestamptz NOT NULL DEFAULT now()
);
"""


def init_schema(conn: psycopg.Connection) -> None:
    """Create all chassis tables; idempotent.

    Args:
        conn: Open connection; committed on success.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(_DDL)
    conn.commit()
