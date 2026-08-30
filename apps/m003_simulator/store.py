"""App-003 data: the synthetic company model and stored simulation runs.

Author: Leif Naess
"""

import json

import psycopg

from apps.m003_simulator.engine import PlantModel

_DDL = """
CREATE TABLE IF NOT EXISTS plants (
    plant_id                    text PRIMARY KEY,
    name                        text NOT NULL,
    quarterly_volume_units      double precision NOT NULL,
    revenue_per_unit_nok        double precision NOT NULL,
    energy_mwh_per_unit         double precision NOT NULL,
    hedged_share                double precision NOT NULL,
    hedged_price_nok_mwh        double precision NOT NULL,
    spot_price_nok_mwh          double precision NOT NULL,
    other_var_cost_per_unit_nok double precision NOT NULL,
    fixed_cost_quarter_nok      double precision NOT NULL,
    spot_sigma                  double precision NOT NULL,
    demand_sigma                double precision NOT NULL,
    other_cost_sigma            double precision NOT NULL
);

CREATE TABLE IF NOT EXISTS simulations (
    simulation_id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    query           text NOT NULL,
    scenario        jsonb NOT NULL,
    result          jsonb NOT NULL,
    narration       text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);
"""

# The fictional company: two Norwegian plants, different hedging profiles so
# an energy shock separates them visibly.
_PLANTS: list[PlantModel] = [
    # Economics chosen so the baseline is healthily profitable and a 40%
    # energy spot shock erases most of one quarter's profit — a dramatic but
    # solvent story (the first cut had a loss-making baseline; see spec log).
    PlantModel(
        plant_id="plant-skien",
        name="Skien Verk",
        quarterly_volume_units=100_000,
        revenue_per_unit_nok=200.0,
        energy_mwh_per_unit=0.12,
        hedged_share=0.6,
        hedged_price_nok_mwh=450.0,
        spot_price_nok_mwh=600.0,
        other_var_cost_per_unit_nok=95.0,
        fixed_cost_quarter_nok=1_500_000.0,
    ),
    PlantModel(
        plant_id="plant-fredrikstad",
        name="Fredrikstad Verk",
        quarterly_volume_units=60_000,
        revenue_per_unit_nok=215.0,
        energy_mwh_per_unit=0.15,
        hedged_share=0.2,
        hedged_price_nok_mwh=460.0,
        spot_price_nok_mwh=600.0,
        other_var_cost_per_unit_nok=101.0,
        fixed_cost_quarter_nok=1_000_000.0,
    ),
]


def init_app_schema(conn: psycopg.Connection) -> None:
    """Create app-003 tables; idempotent.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(_DDL)
    conn.commit()


def seed_plants(conn: psycopg.Connection) -> int:
    """Insert the fictional two-plant company.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO plants VALUES "
            "(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            [
                (
                    p.plant_id,
                    p.name,
                    p.quarterly_volume_units,
                    p.revenue_per_unit_nok,
                    p.energy_mwh_per_unit,
                    p.hedged_share,
                    p.hedged_price_nok_mwh,
                    p.spot_price_nok_mwh,
                    p.other_var_cost_per_unit_nok,
                    p.fixed_cost_quarter_nok,
                    p.spot_sigma,
                    p.demand_sigma,
                    p.other_cost_sigma,
                )
                for p in _PLANTS
            ],
        )
    conn.commit()
    return len(_PLANTS)


def load_plants(conn: psycopg.Connection) -> list[PlantModel]:
    """The company model, ordered by plant id.

    Raises:
        RuntimeError: If no plants are seeded — an empty company must never
            simulate to a quiet zero.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM plants ORDER BY plant_id")
        rows = cur.fetchall()
    if not rows:
        raise RuntimeError("no plants seeded — refusing to simulate an empty company")
    return [PlantModel(*row) for row in rows]


def record_simulation(
    conn: psycopg.Connection,
    query: str,
    scenario: dict[str, object],
    result: dict[str, object],
    narration: str,
) -> int:
    """Persist one completed simulation run.

    Author: Leif Naess
    """
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO simulations (query, scenario, result, narration) "
            "VALUES (%s, %s, %s, %s) RETURNING simulation_id",
            (query, json.dumps(scenario), json.dumps(result), narration),
        )
        row = cur.fetchone()
        if row is None:
            raise RuntimeError("INSERT ... RETURNING produced no row")
        simulation_id = int(row[0])
        cur.execute(
            "INSERT INTO audit_log (event_type, ref_id, detail) VALUES (%s, %s, %s)",
            ("simulation_run", str(simulation_id), json.dumps({"query": query[:200]})),
        )
    conn.commit()
    return simulation_id
