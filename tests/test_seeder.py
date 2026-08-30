"""Tests for deterministic database seeding.

Author: Leif Naess
"""

import psycopg

from apps.m001_maintenance.telemetry import AssetSpec, Fault
from chassis.db import init_schema
from chassis.seeder import seed_assets

SPECS = [
    AssetSpec(asset_id="P-100", baseline_vib_rms=1.0, baseline_temp_c=55.0),
    AssetSpec(
        asset_id="P-101",
        baseline_vib_rms=1.0,
        baseline_temp_c=55.0,
        fault=Fault.BEARING_WEAR,
        fault_severity=3.0,
    ),
]


def _reset(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute("DROP SCHEMA public CASCADE")
        cur.execute("CREATE SCHEMA public")
    conn.commit()
    init_schema(conn)


def _telemetry_checksum(conn: psycopg.Connection) -> tuple[int, float]:
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*), COALESCE(SUM(vib_rms), -1) FROM telemetry")
        row = cur.fetchone()
    assert row is not None
    return int(row[0]), float(row[1])


def test_seed_inserts_expected_row_counts(db_conn: psycopg.Connection) -> None:
    inserted = seed_assets(db_conn, SPECS, duration_hours=72, dt_minutes=10, seed=2026)
    # 72h at 10-min samples = 432 rows per asset, 2 assets.
    assert inserted == 2 * 432
    with db_conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM assets")
        row = cur.fetchone()
    assert row is not None and row[0] == 2
    count, _checksum = _telemetry_checksum(db_conn)
    assert count == 864


def test_seed_is_reproducible(db_conn: psycopg.Connection) -> None:
    seed_assets(db_conn, SPECS, duration_hours=72, dt_minutes=10, seed=2026)
    first = _telemetry_checksum(db_conn)
    _reset(db_conn)
    seed_assets(db_conn, SPECS, duration_hours=72, dt_minutes=10, seed=2026)
    assert _telemetry_checksum(db_conn) == first


def test_assets_get_distinct_series(db_conn: psycopg.Connection) -> None:
    seed_assets(db_conn, SPECS, duration_hours=72, dt_minutes=10, seed=2026)
    with db_conn.cursor() as cur:
        cur.execute(
            "SELECT SUM(vib_rms) FROM telemetry WHERE asset_id = 'P-100' "
            "UNION ALL "
            "SELECT SUM(vib_rms) FROM telemetry WHERE asset_id = 'P-101'"
        )
        healthy, faulty = (float(row[0]) for row in cur.fetchall())
    # The bearing-wear asset must carry visibly more vibration energy.
    assert faulty > healthy * 1.2
