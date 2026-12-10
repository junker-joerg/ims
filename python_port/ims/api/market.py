"""Bounded local common market API with fresh digest-guarded single-VU exports."""
import json
import os
from pathlib import Path
from threading import BoundedSemaphore

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ims.api import market_result_store as archive
from ims.api.seminar import failed, request_json, request_json_source
from ims.market.contract import HORIZONS, INPUT_VERSION, MAX_COHORTS, MAX_VUS, RULE_PARAMETERS
from ims.market.export import single_vu_workbook
from ims.market.presets import CASES, workshop_case
from ims.market.runner import MAX_RESULT_BYTES, calculate
from ims.market.reference import BUNDLE_VERSION, build_bundle, reference_values, calculate as reference_calculate
from ims.desktop.paths import resource_root
from ims.market.transport import wire_payload
from ims.market.explorer import project_result
from ims.market.shock_contract import INPUT_VERSION as SHOCK_VERSION
from ims.market.shock_contract import validate as validate_shock
from ims.market.shock_presets import build_case as build_shock_case
from ims.market.shock_runner import calculate as shock_calculate
from ims.release import VERSION
from ims.strategies.modern_bridge import ContractError, exact


def create_market_app() -> Starlette:
    archive_env = os.environ.get("IMS_MARKET_RESULT_DB")
    archive_path = Path(archive_env).absolute() if archive_env else None
    gate = BoundedSemaphore(1)
    headers = {"Cache-Control": "no-store"}

    async def preset(request):
        try:
            value = exact(await request_json(request), {"case_id", "period_count", "vu_count"}, "$")
            source = workshop_case(value["case_id"], value["period_count"], value["vu_count"])
            return JSONResponse({"valid": True, "title": CASES[value["case_id"]], "source_input": source}, headers=headers)
        except (ValueError, TypeError) as exc:
            return JSONResponse(failed(exc if isinstance(exc, ContractError) else ContractError("$", str(exc))), status_code=422, headers=headers)

    async def reference_preset(request):
        try:
            value = exact(await request_json(request), {"period_count", "workshop", "overrides"}, "$")
            catalog = json.loads((resource_root() / "seminar_cases/bafin_2024_catalog.json").read_text(encoding="utf-8"))
            source = build_bundle(catalog, value["period_count"], value["workshop"], value["overrides"])
            return JSONResponse({"valid": True, "title": source["title"], "source_bundle": source,
                                 "source_input": source["model_input"],
                                 "reference": reference_values(catalog, source["overrides"], source["workshop"])}, headers=headers)
        except (ContractError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
            return JSONResponse(failed(exc if isinstance(exc, ContractError) else ContractError("$", str(exc))), status_code=422, headers=headers)

    async def shock_preset(request):
        try:
            value = exact(await request_json(request), {"case_id", "period_count"}, "$")
            catalog = json.loads((resource_root() / "seminar_cases/bafin_2024_catalog.json").read_text(encoding="utf-8"))
            source = build_shock_case(catalog, value["case_id"], value["period_count"])
            return JSONResponse({"valid": True, "title": source["title"], "shock_bundle": source, "source_input": source["model_input"]}, headers=headers)
        except (ContractError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
            return JSONResponse(failed(exc if isinstance(exc, ContractError) else ContractError("$", str(exc))), status_code=422, headers=headers)

    async def shock_source(request):
        try:
            source, reference = validate_shock(await request_json(request))
            return JSONResponse({"valid": True, "shock_bundle": source, "source_input": source["model_input"], "reference": reference}, headers=headers)
        except (ContractError, ValueError, TypeError, KeyError, ArithmeticError, RecursionError) as exc:
            return JSONResponse(failed(exc if isinstance(exc, ContractError) else ContractError("$", str(exc))), status_code=422, headers=headers)

    def archive_error(message, status):
        return JSONResponse(failed(ContractError("$", message)), status_code=status, headers=headers)

    async def open_result(request):
        if archive_path is None:
            return archive_error("Privates Ergebnisarchiv nicht aktiviert", 404)
        run_id = request.path_params["run_id"]
        try:
            entry = await run_in_threadpool(archive.load, archive_path, run_id)
        except archive.ArchiveError as exc:
            return archive_error(str(exc), 503)
        if entry is None:
            return archive_error("Gespeicherter Lauf nicht gefunden", 404)
        opening_source = request.url.path.endswith("/source.json")
        return Response(entry.source if opening_source else entry.wire, media_type="application/json",
                        headers={**headers, "X-IMS-Saved-Result": run_id, "X-IMS-Archive-Schema": archive.SCHEMA,
                                 "X-IMS-Run-Release": entry.release,
                                 "ETag": '"' + (entry.source_hash if opening_source else entry.result_digest) + '"'})

    async def action(request):
        saving = request.url.path.endswith("/calculate") and request.headers.get("x-ims-save-result") == "1"
        if saving and archive_path is None:
            return archive_error("Privates Ergebnisarchiv nicht aktiviert", 404)
        try:
            value, raw = await request_json_source(request) if saving else (await request_json(request), b"")
            exporting = request.url.path.endswith("/export.xlsx")
            if exporting:
                exact(value, {"source_input", "insurer_id"}, "$")
                if type(value["insurer_id"]) is not int:
                    raise ContractError("$.insurer_id", "Eindeutige Einzel-VU erforderlich")
            source = value["source_input"] if exporting else value
        except ContractError as exc:
            return JSONResponse(failed(exc), status_code=422, headers=headers)
        if not gate.acquire(blocking=False):
            return JSONResponse(failed(ContractError("$", "Eine gemeinsame Marktrechnung läuft bereits")), status_code=409, headers=headers)
        def work():
            try:
                version = source.get("schema_version") if isinstance(source, dict) else None
                result = shock_calculate(source) if version == SHOCK_VERSION else reference_calculate(source) if version == BUNDLE_VERSION else calculate(source)
                if not result["valid"]:
                    return JSONResponse(result, status_code=422, headers=headers)
                if request.url.path.endswith("/explore"):
                    try:
                        view = project_result(result)
                    except (ContractError, ValueError, TypeError, KeyError, ArithmeticError) as exc:
                        return JSONResponse(failed(exc if isinstance(exc, ContractError) else ContractError("$", str(exc))), status_code=422, headers=headers)
                    return JSONResponse(wire_payload(view), headers={**headers, "ETag": '"' + view["content_digest"] + '"'})
                etag = '"' + result["content_digest"] + '"'
                reply = {**headers, "ETag": etag}
                if exporting or request.url.path.endswith("/source.json"):
                    if request.headers.get("if-match") != etag:
                        return JSONResponse(failed(ContractError("$", "Export benötigt denselben unveränderten Marktnachweis")), status_code=412, headers=headers)
                    if exporting:
                        if value["insurer_id"] not in {a["insurer_id"] for a in result["source_input"]["insurers"]}:
                            return JSONResponse(failed(ContractError("$.insurer_id", "VU gehört nicht zum Modellmarkt")), status_code=422, headers=headers)
                        content = single_vu_workbook(result, value["insurer_id"])
                        return Response(content, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={**reply, "Content-Disposition": f'attachment; filename="IMS-VU{value["insurer_id"]}-{result["content_digest"][:12]}.xlsx"'})
                    return Response(json.dumps(source, ensure_ascii=False, allow_nan=False).encode("utf-8"), media_type="application/json", headers={**reply, "Content-Disposition": f'attachment; filename="IMS-Modellmarkt-{result["content_digest"][:12]}.json"'})
                payload = JSONResponse(wire_payload(result), headers=reply)
                if saving:
                    entry = archive.SavedResult(VERSION, version, result["schema_version"],
                                                result["content_digest"], raw, payload.body)
                    try:
                        payload.headers["X-IMS-Saved-Result"] = archive.save(archive_path, entry)
                        payload.headers["X-IMS-Archive-Schema"] = archive.SCHEMA
                    except archive.ArchiveError as exc:
                        return archive_error(str(exc), 503)
                return payload
            finally:
                gate.release()
        return await run_in_threadpool(work)

    return Starlette(routes=[Route("/contract", lambda r: JSONResponse({"schema_version": INPUT_VERSION, "max_vus": MAX_VUS,
        "max_customer_groups": MAX_COHORTS, "horizons": HORIZONS, "rules": {k: sorted(v) for k, v in RULE_PARAMETERS.items()}, "max_result_bytes": MAX_RESULT_BYTES}, headers=headers)),
        Route("/workshop-case", preset, methods=["POST"]), Route("/reference-case", reference_preset, methods=["POST"]),
        Route("/shock-case", shock_preset, methods=["POST"]), Route("/shock-source", shock_source, methods=["POST"]), Route("/calculate", action, methods=["POST"]),
        Route("/explore", action, methods=["POST"]),
        Route("/results/{run_id}/source.json", open_result), Route("/results/{run_id}", open_result),
        Route("/export.xlsx", action, methods=["POST"]), Route("/source.json", action, methods=["POST"])])
