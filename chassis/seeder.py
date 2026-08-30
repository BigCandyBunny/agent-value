"""Deterministic synthetic-data seeding for demos and tests.

Author: Leif Naess
"""

import psycopg

from apps.m001_maintenance.telemetry import AssetSpec, generate_series


def seed_assets(
    conn: psycopg.Connection,
    specs: list[AssetSpec],
    duration_hours: float,
    dt_minutes: float,
    seed: int,
) -> int:
    """Insert assets and their generated telemetry.

    Args:
        conn: Open connection; committed on success.
        specs: Assets to create.
        duration_hours: Telemetry length per asset.
        dt_minutes: Sample interval.
        seed: Base RNG seed; each asset derives its own from it, so the seeded
            database is reproducible end to end.

    Returns:
        Total telemetry rows inserted.

    Author: Leif Naess
    """
    inserted = 0
    with conn.cursor() as cur:
        for offset, spec in enumerate(specs):
            cur.execute(
                "INSERT INTO assets (asset_id, baseline_vib_rms, baseline_temp_c, "
                "fault, fault_severity) VALUES (%s, %s, %s, %s, %s)",
                (
                    spec.asset_id,
                    spec.baseline_vib_rms,
                    spec.baseline_temp_c,
                    spec.fault.value,
                    spec.fault_severity,
                ),
            )
            series = generate_series(spec, duration_hours, dt_minutes, seed + offset)
            rows = [
                (spec.asset_id, float(h), float(v), float(t))
                for h, v, t in zip(
                    series.hours, series.vib_rms, series.temp_c, strict=True
                )
            ]
            cur.executemany(
                "INSERT INTO telemetry (asset_id, hour, vib_rms, temp_c) "
                "VALUES (%s, %s, %s, %s)",
                rows,
            )
            inserted += len(rows)
    conn.commit()
    return inserted
