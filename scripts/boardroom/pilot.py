"""Reproduce the fixed Kfz pilot or export its saved runs without calculating."""
from __future__ import annotations

import argparse
from copy import deepcopy
from decimal import Decimal
import itertools
import json
from pathlib import Path
import tempfile

from ims.api.market_result_store import SavedResult, load, save
from ims.market.shock_presets import build_case, response
from ims.market.shock_runner import calculate
from ims.market.transport import unpack_rows, wire_payload
from ims.release import VERSION

ROOT = Path(__file__).resolve().parents[2]
PAIR = (2012, 2011)  # Allianz, AXA in the pre-existing IMS workshop catalog
LAST_CLOSED, FIRST, ENTRY, LAST = 15, 16, 21, 25
FIELDS = dict(premium="premium_income", operating="operating_expense",
              profit="period_profit", measures="measure_cost",
              insurance="insurance_expense", investment="investment_income")
CASES = tuple("".join(c) for c in itertools.product("01", repeat=2))


def encode(data: object) -> bytes:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def exact_units(value: str) -> int:
    result = Decimal(value) * 10000
    if not result.is_finite() or result != result.to_integral_value():
        raise ValueError("Keine exakte vierstellige Modellgröße")
    return int(result)


def sources(catalog: dict) -> tuple[dict, list[dict]]:
    bundle = build_case(catalog, "google_motor_entry", LAST)
    bundle["comparison"] = "no_shock_vs_shock"
    plan = [response(f"Preisreaktion_{actor}", "price", [actor], "2.7000", "6") for actor in PAIR]
    return bundle, plan


def selected_source(bundle: dict, plan: list[dict], cell: str) -> dict:
    b = deepcopy(bundle)
    b["responses"]["variant"] = [p for p, flag in zip(plan, cell) if flag == "1"]
    return b


def reproduce(archive: Path, bundle: dict, plan: list[dict]) -> dict[str, str]:
    ids = {}
    for cell in CASES:
        b = selected_source(bundle, plan, cell)
        result = calculate(b)
        if not result.get("valid"):
            raise ValueError(f"{cell}: {result.get('issues')}")
        wire = wire_payload(result)
        ids[cell] = save(archive, SavedResult(VERSION, b["schema_version"], wire["schema_version"],
                                             wire["content_digest"], encode(b), encode(wire)))
        print(f"{cell} · {wire['content_digest']}", flush=True)
    return ids


def project(archive: Path, ids: dict[str, str], bundle: dict, plan: list[dict]) -> dict:
    if set(ids) != set(CASES):
        raise ValueError("Alle vier Kombinationen müssen vollständig sein")
    briefing, runs = None, {}
    for cell in CASES:
        entry = load(archive, ids[cell])
        if entry is None:
            raise ValueError(f"Vollständiger Archivlauf {cell} fehlt")
        source = selected_source(bundle, plan, cell)
        if entry.source != encode(source):
            raise ValueError(f"Archivlauf {cell} gehört nicht zu diesem Pilotfall")
        wire = json.loads(entry.wire)
        variant = wire["sides"]["variant"]
        market = {r["period"]: r for r in unpack_rows(variant["market_rows"])
                  if r["sector_id"] == "motor"}
        rows = {(r["insurer_id"], r["period"]): r for r in unpack_rows(variant["vu_rows"])
                if r["sector_id"] == "motor" and r["insurer_id"] in PAIR}
        pre = {}
        company_results, monthly = {}, {}
        for n, actor in enumerate(PAIR):
            last = rows[actor, LAST_CLOSED]
            pre[str(actor)] = {"period": LAST_CLOSED, "quantity": exact_units(last["covered_quantity"]),
                               "premiums": exact_units(last["premium_income"]),
                               "marketPremiums": exact_units(market[LAST_CLOSED]["premium_income"]),
                               "currentPrice": exact_units(last["quoted_price"])}
            totals = dict.fromkeys(FIELDS, 0)
            series = []
            for t in range(FIRST, LAST + 1):
                row = rows[actor, t]
                values = {key: exact_units(row[field]) for key, field in FIELDS.items()}
                if values["premium"] + values["investment"] - values["insurance"] - values["operating"] != values["profit"]:
                    raise ValueError("GuV-Brücke stimmt nicht")
                if values["measures"] != (60000 if cell[n] == "1" and t == FIRST else 0):
                    raise ValueError("Budget und Buchungsperiode passen nicht")
                if cell[n] == "1" and t == ENTRY and exact_units(row["quoted_price"]) != 27000:
                    raise ValueError("Preis und Wirksamkeitsdatum passen nicht")
                series.append([values[k] for k in ("premium", "operating", "profit", "measures")])
                for key, value in values.items():
                    totals[key] += value
            company_results[str(actor)] = {"totals": totals, "snapshot": {
                "period": ENTRY - 1, "quantity": exact_units(rows[actor, ENTRY - 1]["covered_quantity"])}}
            monthly[str(actor)] = series
        if briefing is not None and pre != briefing:
            raise ValueError("Vorstandsvorlage ändert sich vor der Entscheidung")
        briefing = pre
        runs[cell] = {"firms": company_results, "series": monthly,
                      "marketPremium": sum(exact_units(market[t]["premium_income"]) for t in range(FIRST, LAST + 1)),
                      "hash": entry.result_digest, "inputHash": entry.source_hash, "archiveId": entry.run_id}
    return {"schema": "ims.boardroom-kfz.v1", "release": entry.release,
            "caseId": bundle["case_id"], "seed": bundle["model_input"]["seed"],
            "briefing": briefing, "plan": [{"id": a, "price": "2.7000", "cost": "6"} for a in PAIR], "runs": runs}


def write_atomic(path: Path, data: bytes) -> None:
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        handle.write(data)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("calculate", "reopen"))
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--ids", type=Path, required=True, help="Local manifest with archive IDs")
    parser.add_argument("--out", type=Path, required=True, help="Projection JS consumed by the boardroom")
    args = parser.parse_args()
    bundle, plan = sources(json.loads((ROOT / "seminar_cases/bafin_2024_catalog.json").read_text(encoding="utf-8")))
    ids = reproduce(args.archive, bundle, plan) if args.action == "calculate" else json.loads(args.ids.read_bytes())
    payload = project(args.archive, ids, bundle, plan)
    write_atomic(args.out, b"const pilot = " + encode(payload) + b";\nconst runs = pilot.runs;\n")
    if args.action == "calculate":
        write_atomic(args.ids, encode(ids) + b"\n")


if __name__ == "__main__":
    main()
