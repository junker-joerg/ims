from __future__ import annotations

import asyncio
import os
from pathlib import Path
from threading import BoundedSemaphore, Event
from typing import Any, Protocol

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from ims.release import VERSION as APP_VERSION

from ims.api.ict_workshop import create_ict_app
from ims.api.guided_period_chain_routes import create_guided_chain_app
from ims.api.seminar import create_seminar_app
from ims.api.market import create_market_app
from ims.api.management_case import create_management_app

from ims.accounting.insurer_balance import (
    build_insurer_balance,
    insurer_balance_workbench_contract_payload,
)
from ims.accounting.insurer_balance_workbook import build_insurer_balance_workbook
from ims.accounting.four_sector_balance import (
    build_four_sector_balance,
    four_sector_balance_contract_payload,
)
from ims.accounting.health_period_chain import run_health_period_chain
from ims.accounting.life_period_chain import run_life_policy_period_chain
from ims.accounting.model_balance_contract import (
    MODEL_BALANCE_CONTRACT_V1_VERSION,
    model_balance_contract_payload,
)
from ims.accounting.solvency_model_balance import (
    build_solvency_model_balance,
    solvency_model_balance_contract_payload,
)
from ims.accounting.solvency_scenario_shocks import (
    build_solvency_scenario_shocks,
    solvency_scenario_shocks_contract_payload,
)
from ims.accounting.solvency_risk_modules import (
    build_solvency_risk_modules,
    solvency_risk_modules_contract_payload,
)
from ims.accounting.solvency_risk_aggregation import (
    build_solvency_risk_aggregation,
    solvency_risk_aggregation_contract_payload,
)
from ims.accounting.solvency_capital_readiness import (
    build_solvency_capital_readiness,
    solvency_capital_readiness_contract_payload,
)
from ims.accounting.solvency_capital_workbook import build_solvency_capital_workbook
from ims.api.metadata_import import MetadataImportError
from ims.api.metadata import METADATA_SCHEMA_VERSION, metadata_capabilities
from ims.api.metadata_consistency import metadata_consistency_payload
from ims.api.metadata_repository import LazyWorkbenchMetadataRepository
from ims.api.life_result_delivery import (
    LIFE_API_TIMEOUT_SECONDS,
    LifeResultError,
    contract_payload as life_result_contract_payload,
    digest as life_result_digest,
    get_life_result,
    list_life_results,
    parse_start as parse_life_result_start,
    persist_life_result,
    replay_life_result,
)
from ims.api.life_result_workbook import build_life_result_workbook
from ims.api.health_result_delivery import (
    HEALTH_API_TIMEOUT_SECONDS,
    HealthResultError,
    contract_payload as health_result_contract_payload,
    digest as health_result_digest,
    get_health_result,
    list_health_results,
    parse_start as parse_health_result_start,
    persist_health_result,
    replay_health_result,
)
from ims.api.health_result_exports import (
    build_health_result_csv,
    build_health_result_json,
    build_health_result_workbook,
)
from ims.api.life_workshop_presets import life_workshop_presets_payload
from ims.api.core_validation_carryover_probe_contract import (
    core_validation_carryover_probe_api_contract_payload,
)
from ims.api.controlled_execution_adapter import run_controlled_execution_adapter
from ims.api.run_control_adapter_start import (
    AdapterRunner,
    RunControlAdapterStartError,
    start_run_control_adapter,
)
from ims.api.run_control_dry_run import dry_run_run_control_request, dry_run_run_control_request_payload
from ims.api.run_control_dry_run_contract import run_control_dry_run_contract_payload
from ims.api.run_control_execution_history import get_run_control_execution_history
from ims.api.run_control_execution_result_store import get_run_control_execution_result
from ims.api.run_control_execution_release import (
    build_default_execution_release_profiles,
    check_run_control_execution_release,
    parse_run_control_execution_release_payload,
)
from ims.api.run_control_preflight import preflight_run_control_from_repository
from ims.api.run_control_adapter_result_api_contract import run_control_adapter_result_api_contract_payload
from ims.api.run_control_adapter_start_contract import run_control_adapter_start_contract_payload
from ims.api.run_control_core_diagnostics_bridge import build_run_control_core_diagnostics_bridge
from ims.api.run_control_queue import (
    enqueue_run_control_request_object,
    get_run_control_queue_entry,
)
from ims.api.run_control_queue_action_plan import build_run_control_queue_action_plan
from ims.api.run_control_queue_overview import run_control_queue_detail_payload, run_control_queue_overview_payload
from ims.api.run_control_requests import run_control_request_contract_payload
from ims.api.strategy_execution_candidate_store import (
    STRATEGY_EXECUTION_CANDIDATE_OVERVIEW_VERSION,
    STRATEGY_EXECUTION_CANDIDATE_STORE_VERSION,
    StrategyExecutionCandidateStoreError,
    get_strategy_execution_candidate,
    list_strategy_execution_candidates,
    persist_strategy_execution_candidate,
    strategy_execution_candidate_overview_unavailable_payload,
    strategy_execution_candidate_store_contract_payload,
)
from ims.api.strategy_execution_candidate_run_control import (
    StrategyExecutionCandidateRunControlError,
    check_strategy_execution_candidate_run_control_release,
    parse_strategy_execution_candidate_run_control_request,
    strategy_execution_candidate_run_control_contract_payload,
    strategy_execution_candidate_run_control_error_payload,
)
from ims.api.strategy_execution_period_chain_resolution import (
    resolve_strategy_execution_period_chain_input,
    strategy_execution_period_chain_resolution_contract_payload,
    strategy_execution_period_chain_resolution_error_payload,
)
from ims.api.strategy_execution_period_chain_build import (
    build_strategy_execution_period_chain,
    strategy_execution_period_chain_build_contract_payload,
    strategy_execution_period_chain_build_error_payload,
)
from ims.api.strategy_execution_period_chain_five_period_build import (
    build_strategy_execution_five_period_chain,
    strategy_execution_five_period_chain_build_contract_payload,
    strategy_execution_five_period_chain_build_error_payload,
)
from ims.api.strategy_execution_period_chain_five_period_effect_probe import (
    StrategyExecutionFivePeriodEffectProbeError,
    parse_strategy_execution_five_period_effect_probe_request,
    run_strategy_execution_five_period_effect_probe,
    strategy_execution_five_period_effect_probe_contract_payload,
    strategy_execution_five_period_effect_probe_error_payload,
)
from ims.api.strategy_execution_period_chain_five_period_effect_probe_start import (
    StrategyExecutionFivePeriodEffectProbeStartError,
    get_strategy_execution_five_period_effect_probe_history,
    get_strategy_execution_five_period_effect_probe_result,
    parse_strategy_execution_five_period_effect_probe_start_request,
    start_strategy_execution_five_period_effect_probe,
    strategy_execution_five_period_effect_probe_start_contract_payload,
    strategy_execution_five_period_effect_probe_start_error_payload,
)
from ims.api.strategy_execution_period_chain_extended_probe import (
    EXTENDED_PROBE_REQUEST_VERSION,
    ExtendedProbeError,
    parse_extended_probe_request,
    run_extended_probe,
)
from ims.api.strategy_execution_result_bundle import ResultBundleError, build_result_bundle
from ims.api.strategy_execution_period_chain_store import (
    STRATEGY_EXECUTION_PERIOD_CHAIN_OVERVIEW_VERSION,
    StrategyExecutionPeriodChainStoreError,
    get_strategy_execution_period_chain,
    list_strategy_execution_period_chains,
    persist_strategy_execution_period_chain,
    strategy_execution_period_chain_overview_unavailable_payload,
    strategy_execution_period_chain_store_contract_payload,
    strategy_execution_period_chain_store_error_payload,
)
from ims.api.strategy_execution_period_chain_run_control import (
    STRATEGY_EXECUTION_PERIOD_CHAIN_RUN_CONTROL_REQUEST_VERSION,
    StrategyExecutionPeriodChainRunControlError,
    check_strategy_execution_period_chain_run_control_release,
    parse_strategy_execution_period_chain_run_control_request,
    strategy_execution_period_chain_run_control_contract_payload,
    strategy_execution_period_chain_run_control_error_payload,
)
from ims.api.strategy_execution_period_chain_effect_probe import (
    StrategyExecutionPeriodChainEffectProbeError,
    StrategyExecutionPeriodChainEffectProbeRunner,
    parse_strategy_execution_period_chain_effect_probe_request,
    run_strategy_execution_period_chain_effect_probe,
    strategy_execution_period_chain_effect_probe_contract_payload,
    strategy_execution_period_chain_effect_probe_error_payload,
)
from ims.api.strategy_execution_period_chain_effect_probe_start import (
    StrategyExecutionPeriodChainEffectProbeStartError,
    get_strategy_execution_period_chain_effect_probe_history,
    get_strategy_execution_period_chain_effect_probe_result,
    start_strategy_execution_period_chain_effect_probe,
    strategy_execution_period_chain_effect_probe_start_contract_payload,
    strategy_execution_period_chain_effect_probe_start_error_payload,
)
from ims.api.strategy_execution_candidate_effect_probe import (
    StrategyExecutionCandidateEffectProbeError,
    StrategyExecutionCandidateEffectProbeRunner,
    parse_strategy_execution_candidate_effect_probe_request,
    run_strategy_execution_candidate_effect_probe,
    strategy_execution_candidate_effect_probe_contract_payload,
    strategy_execution_candidate_effect_probe_error_payload,
)
from ims.api.strategy_execution_candidate_effect_probe_start import (
    StrategyExecutionCandidateEffectProbeStartError,
    get_strategy_execution_candidate_effect_probe_history,
    get_strategy_execution_candidate_effect_probe_result,
    start_strategy_execution_candidate_effect_probe,
    strategy_execution_candidate_effect_probe_start_contract_payload,
    strategy_execution_candidate_effect_probe_start_error_payload,
)
from ims.engine.core_validation_overview import build_core_validation_overview
from ims.model.health_sector_contract import (
    HEALTH_SECTOR_CONTRACT_V1_VERSION,
    health_sector_contract_payload,
)
from ims.model.legacy_damage_adapter import legacy_damage_adapter_contract_payload
from ims.model.life_sector_contract import (
    LIFE_SECTOR_CONTRACT_V1_VERSION,
    life_sector_contract_payload,
)
from ims.model.life_sector_v3_contract import life_sector_v3_contract_payload
from ims.model.sector_taxonomy import sector_taxonomy_payload
from ims.model.solvency_scope_contract import solvency_scope_contract_payload
from ims.strategies.sector_strategy_plan import (
    sector_strategy_plan_contract_payload,
    sector_strategy_plan_invalid_json_payload,
    validate_sector_strategy_plan,
)
from ims.strategies import (
    STRATEGY_ASSIGNMENT_DRAFT_VALIDATION_VERSION,
    STRATEGY_ASSIGNMENT_SNAPSHOT_CONTEXT_VALIDATION_VERSION,
    STRATEGY_ASSIGNMENT_SNAPSHOT_MATERIALIZATION_VERSION,
    STRATEGY_ASSIGNMENT_SNAPSHOT_MATERIALIZATION_VALIDATION_VERSION,
    STRATEGY_ASSIGNMENT_SNAPSHOT_TRANSLATION_VERSION,
    STRATEGY_ASSIGNMENT_VU_SNAPSHOT_MATERIALIZATION_VALIDATION_VERSION,
    STRATEGY_ASSIGNMENT_VU_SNAPSHOT_MATERIALIZATION_VERSION,
    STRATEGY_ASSIGNMENT_VU_SNAPSHOT_STATE_VALIDATION_VERSION,
    STRATEGY_EXECUTION_CANDIDATE_BUILD_VERSION,
    STRATEGY_EXECUTION_CANDIDATE_INPUT_VERSION,
    STRATEGY_EXECUTION_CANDIDATE_VALIDATION_VERSION,
    STRATEGY_EXECUTION_CANDIDATE_VERSION,
    STRATEGY_EXECUTION_PERIOD_CHAIN_INPUT_VERSION,
    STRATEGY_EXECUTION_PERIOD_CHAIN_VALIDATION_VERSION,
    STRATEGY_EXECUTION_PERIOD_CHAIN_VERSION,
    build_default_strategy_execution_scenario_profiles,
    build_strategy_execution_candidate,
    materialize_strategy_assignment_snapshots,
    materialize_strategy_assignment_vu_snapshots,
    strategy_assignment_contract_payload,
    strategy_assignment_draft_contract_payload,
    strategy_assignment_snapshot_context_contract_payload,
    strategy_assignment_snapshot_materialization_contract_payload,
    strategy_assignment_snapshot_materialization_operation_contract_payload,
    strategy_assignment_snapshot_materialization_validation_contract_payload,
    strategy_assignment_snapshot_translation_contract_payload,
    strategy_assignment_vu_snapshot_materialization_contract_payload,
    strategy_assignment_vu_snapshot_materialization_operation_contract_payload,
    strategy_assignment_vu_snapshot_materialization_validation_contract_payload,
    strategy_assignment_vu_snapshot_state_contract_payload,
    strategy_catalog_payload,
    strategy_execution_candidate_contract_payload,
    strategy_execution_candidate_build_contract_payload,
    strategy_execution_period_chain_contract_payload,
    strategy_execution_period_chain_bounded_runner_contract_payload,
    strategy_execution_period_chain_horizon_contract_payload,
    strategy_execution_period_chain_validation_contract_payload,
    strategy_execution_scenario_profile_root,
    strategy_execution_candidate_validation_contract_payload,
    translate_strategy_assignment_draft,
    validate_strategy_assignment_draft,
    validate_strategy_assignment_snapshot_context,
    validate_strategy_assignment_snapshot_materialization_input,
    validate_strategy_assignment_vu_snapshot_materialization_input,
    validate_strategy_assignment_vu_snapshot_state,
    validate_strategy_execution_candidate_input,
    validate_strategy_execution_period_chain_input,
)

try:
    from fastapi import FastAPI
except ModuleNotFoundError:  # pragma: no cover - exercised implicitly when FastAPI is absent.
    FastAPI = None  # type: ignore[assignment]

APP_NAME = "IMS Workbench"


class MetadataRepositoryReader(Protocol):
    def list_scenarios(self) -> dict[str, object]:
        ...

    def get_scenario(self, scenario_id: str) -> dict[str, object] | None:
        ...

    def list_runs(self) -> dict[str, object]:
        ...

    def get_run(self, run_id: str) -> dict[str, object] | None:
        ...

    def metadata_source(self) -> dict[str, object]:
        ...


def _repo_root() -> Path:
    from ims.desktop.paths import resource_root

    return resource_root()


def _frontend_dist_dir() -> Path:
    configured = os.environ.get("IMS_FRONTEND_DIST")
    if configured:
        return Path(configured).expanduser().resolve()
    return _repo_root() / "frontend" / "dist"


def _metadata_db_path() -> Path | str:
    configured = os.environ.get("IMS_METADATA_DB")
    if configured:
        return Path(configured).expanduser().resolve()
    return ":memory:"


def _version_payload() -> dict[str, str]:
    return {
        "name": APP_NAME,
        "version": APP_VERSION,
        "api": "ims.api",
    }


def _core_validation_overview_payload() -> dict[str, Any]:
    root = _repo_root()
    fixture_dir = root / "tests" / "fixtures"
    return build_core_validation_overview(
        legacy_fixture_path=fixture_dir / "legacy_validation_bundle.json",
        period_plan_paths=[
            fixture_dir / "replay_vu14_period_plan.json",
            fixture_dir / "replay_vusk1_period_plan.json",
        ],
    ).to_dict()


def _not_found_payload(resource: str, item_id: str) -> dict[str, object]:
    return {
        "error": {
            "code": "metadata_not_found",
            "resource": resource,
            "id": item_id,
            "message": f"{resource} metadata not found",
        }
    }


def _run_control_dry_run_error_payload(message: str) -> dict[str, object]:
    return {
        "status": "error",
        "mode": "run_control_dry_run",
        "message": message,
        "issues": [message],
        "writes_performed": False,
        "execution_performed": False,
    }


def _strategy_assignment_draft_invalid_json_payload() -> dict[str, object]:
    return {
        "schema_version": STRATEGY_ASSIGNMENT_DRAFT_VALIDATION_VERSION,
        "mode": "strategy_assignment_draft_validation",
        "status": "error",
        "valid": False,
        "submitted_schema_version": None,
        "assignment_count": 0,
        "validated_assignment_count": 0,
        "issue_count": 1,
        "issues": [
            {
                "path": "$",
                "code": "invalid_json",
                "message": "Strategiezuordnungsentwurf ist kein gueltiges JSON",
            }
        ],
        "writes_performed": False,
        "snapshots_created": False,
        "execution_performed": False,
        "simulation_performed": False,
        "historical_full_equality_claim": False,
    }


def _strategy_assignment_snapshot_translation_invalid_json_payload() -> dict[str, object]:
    return {
        "schema_version": STRATEGY_ASSIGNMENT_SNAPSHOT_TRANSLATION_VERSION,
        "mode": "strategy_assignment_snapshot_translation",
        "status": "error",
        "draft_valid": False,
        "translation_complete": False,
        "draft_id": None,
        "label": None,
        "assignment_count": 0,
        "translated_assignment_count": 0,
        "issue_count": 1,
        "issues": [
            {
                "path": "$",
                "code": "invalid_json",
                "message": "Strategiezuordnungsentwurf ist kein gueltiges JSON",
            }
        ],
        "entries": [],
        "defaults_applied": False,
        "snapshot_materialization_ready": False,
        "writes_performed": False,
        "snapshots_created": False,
        "execution_performed": False,
        "simulation_performed": False,
        "historical_full_equality_claim": False,
    }


def _strategy_assignment_snapshot_context_invalid_json_payload() -> dict[str, object]:
    return {
        "schema_version": STRATEGY_ASSIGNMENT_SNAPSHOT_CONTEXT_VALIDATION_VERSION,
        "mode": "strategy_assignment_snapshot_context_validation",
        "status": "error",
        "valid": False,
        "draft_valid": False,
        "translation_complete": False,
        "submitted_schema_version": None,
        "draft_id": None,
        "period": None,
        "expected_entry_count": 0,
        "validated_entry_count": 0,
        "expected_value_count": 0,
        "validated_value_count": 0,
        "resolved_value_count": 0,
        "explicitly_open_value_count": 0,
        "all_context_values_supplied": False,
        "issue_count": 1,
        "issues": [
            {
                "path": "$",
                "code": "invalid_json",
                "message": "Snapshot-Kontextanfrage ist kein gueltiges JSON",
            }
        ],
        "defaults_applied": False,
        "context_values_consumed": False,
        "snapshot_loader_invocation_performed": False,
        "snapshot_materialization_ready": False,
        "writes_performed": False,
        "snapshots_created": False,
        "execution_performed": False,
        "simulation_performed": False,
        "historical_full_equality_claim": False,
    }


def _strategy_assignment_snapshot_materialization_validation_invalid_json_payload() -> dict[
    str, object
]:
    return {
        "schema_version": (
            STRATEGY_ASSIGNMENT_SNAPSHOT_MATERIALIZATION_VALIDATION_VERSION
        ),
        "mode": "strategy_assignment_snapshot_materialization_validation",
        "status": "error",
        "valid": False,
        "base_context_valid": False,
        "draft_id": None,
        "period": None,
        "expected_vn_entry_count": 0,
        "validated_vn_entry_count": 0,
        "validated_nested_value_count": 0,
        "nested_loader_invocation_count": 0,
        "issue_count": 1,
        "issues": [
            {
                "stage": "base_context",
                "path": "$",
                "code": "invalid_json",
                "message": "Materialisierungspruefung ist kein gueltiges JSON",
            }
        ],
        "materialization_input_valid": False,
        "context_values_inspected": False,
        "context_values_consumed": False,
        "nested_loader_results_retained": False,
        "snapshot_loader_invocation_performed": False,
        "snapshot_materialization_ready": False,
        "writes_performed": False,
        "snapshots_created": False,
        "execution_performed": False,
        "simulation_performed": False,
        "historical_full_equality_claim": False,
    }


def _strategy_assignment_vu_snapshot_materialization_validation_invalid_json_payload() -> dict[
    str, object
]:
    return {
        "schema_version": (
            STRATEGY_ASSIGNMENT_VU_SNAPSHOT_MATERIALIZATION_VALIDATION_VERSION
        ),
        "mode": "strategy_assignment_vu_snapshot_materialization_validation",
        "status": "error",
        "valid": False,
        "policy_valid": False,
        "base_context_valid": False,
        "submitted_schema_version": None,
        "draft_id": None,
        "period": None,
        "expected_vu_entry_count": 0,
        "validated_vu_entry_count": 0,
        "expected_value_count": 0,
        "validated_value_count": 0,
        "rejected_fallback_count": 0,
        "issue_count": 1,
        "issues": [
            {
                "stage": "input_contract",
                "path": "$",
                "code": "invalid_json",
                "message": "VU-Materialisierungspruefung ist kein gueltiges JSON",
            }
        ],
        "threshold_values_cross_checked_against_actor_state": False,
        "context_values_inspected": False,
        "context_values_consumed": False,
        "snapshot_loader_invocation_performed": False,
        "snapshot_materialization_ready": False,
        "writes_performed": False,
        "snapshots_created": False,
        "execution_performed": False,
        "simulation_performed": False,
        "historical_rng_equality_claim": False,
        "historical_full_equality_claim": False,
    }


def _strategy_assignment_vu_snapshot_materialization_contract_payload() -> dict[
    str, object
]:
    return {
        **strategy_assignment_vu_snapshot_materialization_contract_payload(),
        "operation": (
            strategy_assignment_vu_snapshot_materialization_operation_contract_payload()
        ),
    }


def _strategy_assignment_vu_snapshot_state_validation_invalid_json_payload() -> dict[
    str, object
]:
    return {
        "schema_version": STRATEGY_ASSIGNMENT_VU_SNAPSHOT_STATE_VALIDATION_VERSION,
        "mode": "strategy_assignment_vu_snapshot_state_validation",
        "status": "error",
        "valid": False,
        "input_valid": False,
        "state_shape_valid": False,
        "submitted_state_schema_version": None,
        "draft_id": None,
        "period": None,
        "expected_state_entry_count": 0,
        "validated_state_entry_count": 0,
        "expected_provenance_check_count": 0,
        "matched_provenance_check_count": 0,
        "expected_threshold_check_count": 0,
        "matched_threshold_check_count": 0,
        "issue_count": 1,
        "issues": [
            {
                "stage": "request_contract",
                "path": "$",
                "code": "invalid_json",
                "message": "VU-Zustandspruefung ist kein gueltiges JSON",
            }
        ],
        "threshold_values_cross_checked_against_actor_state": False,
        "draw_values_cross_checked_against_draw_plan": False,
        "state_values_inspected": False,
        "state_values_consumed": False,
        "snapshot_loader_invocation_performed": False,
        "snapshot_materialization_ready": False,
        "writes_performed": False,
        "snapshots_created": False,
        "execution_performed": False,
        "simulation_performed": False,
        "historical_rng_equality_claim": False,
        "historical_full_equality_claim": False,
    }


def _strategy_execution_candidate_validation_invalid_json_payload() -> dict[
    str, object
]:
    return {
        "schema_version": STRATEGY_EXECUTION_CANDIDATE_VALIDATION_VERSION,
        "input_schema_version": STRATEGY_EXECUTION_CANDIDATE_INPUT_VERSION,
        "candidate_schema_version": STRATEGY_EXECUTION_CANDIDATE_VERSION,
        "mode": "strategy_execution_candidate_validation",
        "status": "error",
        "valid": False,
        "request_shape_valid": False,
        "vn_context_valid": False,
        "vu_input_valid": False,
        "vu_state_valid": False,
        "scenario_profile_reference_valid": False,
        "vn_process_input_valid": False,
        "identifiers_consistent": False,
        "submitted_schema_version": None,
        "draft_id": None,
        "period": None,
        "expected_vu_entry_count": 0,
        "validated_vu_entry_count": 0,
        "expected_vn_entry_count": 0,
        "validated_vn_entry_count": 0,
        "expected_vn_process_target_count": 0,
        "validated_vn_process_target_count": 0,
        "nested_validation_loader_invocation_count": 0,
        "issue_count": 1,
        "issues": [
            {
                "stage": "input_contract",
                "path": "$",
                "code": "invalid_json",
                "message": "Kandidateneingang ist kein gueltiges JSON",
            }
        ],
        "partial_candidate_returned": False,
        "scenario_profile_resolved": False,
        "source_values_consumed": False,
        "snapshot_loader_invocation_performed": False,
        "snapshots_created": False,
        "server_side_rematerialization_performed": False,
        "digest_calculation_performed": False,
        "candidate_created": False,
        "candidate_persisted": False,
        "run_control_connected": False,
        "runner_invocation_performed": False,
        "execution_performed": False,
        "simulation_performed": False,
        "historical_rng_equality_claim": False,
        "historical_full_equality_claim": False,
    }


def _strategy_execution_period_chain_validation_invalid_json_payload() -> dict[
    str, object
]:
    return {
        "schema_version": STRATEGY_EXECUTION_PERIOD_CHAIN_VALIDATION_VERSION,
        "input_schema_version": STRATEGY_EXECUTION_PERIOD_CHAIN_INPUT_VERSION,
        "period_chain_schema_version": STRATEGY_EXECUTION_PERIOD_CHAIN_VERSION,
        "candidate_schema_version": STRATEGY_EXECUTION_CANDIDATE_VERSION,
        "mode": "strategy_execution_period_chain_validation",
        "status": "error",
        "valid": False,
        "request_shape_valid": False,
        "horizon_valid": False,
        "candidate_references_valid": False,
        "transitions_valid": False,
        "identifiers_consistent": False,
        "submitted_schema_version": None,
        "run_index": None,
        "max_periods": None,
        "first_period": None,
        "last_period": None,
        "expected_candidate_count": 0,
        "validated_candidate_count": 0,
        "expected_transition_count": 0,
        "validated_transition_count": 0,
        "vu_carryover_transition_count": 0,
        "vn_carryover_transition_count": 0,
        "issue_count": 1,
        "issues": [
            {
                "stage": "input_contract",
                "path": "$",
                "code": "invalid_json",
                "message": "Periodenkettendokument ist kein gueltiges JSON",
            }
        ],
        "partial_chain_returned": False,
        "candidate_reference_digest_identity_checked": True,
        "candidate_storage_resolved": False,
        "candidate_content_digest_reverified": False,
        "candidate_context_cross_checked": False,
        "period_chain_created": False,
        "period_chain_persisted": False,
        "source_values_consumed": False,
        "carryover_invocation_performed": False,
        "runner_invocation_performed": False,
        "writes_performed": False,
        "execution_performed": False,
        "simulation_performed": False,
        "automatic_historical_rule_selection_performed": False,
        "historical_rng_equality_claim": False,
        "historical_full_equality_claim": False,
        "next_gate": "PR148",
    }


def _strategy_execution_candidate_build_invalid_json_payload() -> dict[
    str, object
]:
    return {
        "schema_version": STRATEGY_EXECUTION_CANDIDATE_BUILD_VERSION,
        "input_schema_version": STRATEGY_EXECUTION_CANDIDATE_INPUT_VERSION,
        "candidate_schema_version": STRATEGY_EXECUTION_CANDIDATE_VERSION,
        "mode": "strategy_execution_candidate_build",
        "status": "error",
        "build_complete": False,
        "input_valid": False,
        "draft_id": None,
        "period": None,
        "profile_id": None,
        "profile_content_digest": None,
        "expected_vu_snapshot_count": 0,
        "vu_snapshot_count": 0,
        "expected_vn_snapshot_count": 0,
        "vn_snapshot_count": 0,
        "vn_process_snapshot_count": 0,
        "rematerialization_snapshot_loader_invocation_count": 0,
        "issue_count": 1,
        "issues": [
            {
                "stage": "input_contract",
                "path": "$",
                "code": "invalid_json",
                "message": "Kandidatenbau-Eingang ist kein gueltiges JSON",
            }
        ],
        "candidate": None,
        "partial_candidate_returned": False,
        "scenario_profile_resolved": False,
        "source_values_consumed": False,
        "snapshot_loader_invocation_performed": False,
        "snapshots_created": False,
        "server_side_rematerialization_performed": False,
        "canonical_loaded_scenario_created": False,
        "profile_digest_calculation_performed": False,
        "digest_calculation_performed": False,
        "candidate_created": False,
        "candidate_persisted": False,
        "writes_performed": False,
        "run_control_connected": False,
        "runner_invocation_performed": False,
        "execution_performed": False,
        "simulation_performed": False,
        "historical_rng_equality_claim": False,
        "historical_full_equality_claim": False,
    }


def _strategy_execution_candidate_store_error_payload(
    code: str,
    message: str,
) -> dict[str, object]:
    return {
        "schema_version": STRATEGY_EXECUTION_CANDIDATE_STORE_VERSION,
        "mode": "strategy_execution_candidate_store",
        "status": "error",
        "issue_count": 1,
        "issues": [{"code": code, "message": message}],
        "record": None,
        "storage_release_confirmed": False,
        "candidate_rebuilt": False,
        "pre_storage_digest_verified": False,
        "post_storage_digest_verified": False,
        "candidate_persisted": False,
        "new_record_created": False,
        "replayed": False,
        "writes_performed": False,
        "run_control_connected": False,
        "runner_invocation_performed": False,
        "execution_performed": False,
        "simulation_performed": False,
        "historical_rng_equality_claim": False,
        "historical_full_equality_claim": False,
    }


def _strategy_execution_candidate_overview_error_payload(
    code: str,
    message: str,
) -> dict[str, object]:
    return {
        "schema_version": STRATEGY_EXECUTION_CANDIDATE_OVERVIEW_VERSION,
        "mode": "strategy_execution_candidate_overview_read_only",
        "status": "error",
        "candidate_count": 0,
        "candidates": [],
        "all_candidate_digests_verified": False,
        "issue_count": 1,
        "issues": [{"code": code, "message": message}],
        "writes_performed": False,
        "run_control_connected": False,
        "run_control_release_check_available": True,
        "runner_invocation_performed": False,
        "execution_performed": False,
        "simulation_performed": False,
        "historical_rng_equality_claim": False,
        "historical_full_equality_claim": False,
    }


def _strategy_execution_period_chain_overview_error_payload(
    code: str,
    message: str,
) -> dict[str, object]:
    return {
        "schema_version": STRATEGY_EXECUTION_PERIOD_CHAIN_OVERVIEW_VERSION,
        "mode": "strategy_execution_period_chain_overview_read_only",
        "status": "error",
        "period_chain_count": 0,
        "period_chains": [],
        "all_period_chain_digests_verified": False,
        "issue_count": 1,
        "issues": [{"code": code, "message": message}],
        "writes_performed": False,
        "execution_performed": False,
        "simulation_performed": False,
        "historical_full_equality_claim": False,
        "next_gate": "PR148",
    }


def _strategy_assignment_vu_snapshot_materialization_invalid_json_payload() -> dict[
    str, object
]:
    return {
        "schema_version": STRATEGY_ASSIGNMENT_VU_SNAPSHOT_MATERIALIZATION_VERSION,
        "mode": "strategy_assignment_vu_snapshot_materialization",
        "status": "error",
        "input_valid": False,
        "materialization_complete": False,
        "draft_id": None,
        "period": None,
        "expected_snapshot_count": 0,
        "snapshot_count": 0,
        "snapshot_loader_invocation_count": 0,
        "issue_count": 1,
        "issues": [
            {
                "stage": "input_validation.request_contract",
                "path": "$",
                "code": "invalid_json",
                "message": "VU-Snapshot-Materialisierung ist kein gueltiges JSON",
            }
        ],
        "snapshots": [],
        "state_provenance_validated": False,
        "context_values_consumed": False,
        "state_values_consumed": False,
        "snapshot_loader_invocation_performed": False,
        "partial_results_returned": False,
        "writes_performed": False,
        "persistence_performed": False,
        "execution_ready": False,
        "execution_performed": False,
        "runner_invoked": False,
        "simulation_performed": False,
        "historical_rng_equality_claim": False,
        "historical_full_equality_claim": False,
    }


def _strategy_assignment_snapshot_materialization_invalid_json_payload() -> dict[
    str, object
]:
    return {
        "schema_version": STRATEGY_ASSIGNMENT_SNAPSHOT_MATERIALIZATION_VERSION,
        "mode": "strategy_assignment_snapshot_materialization",
        "status": "error",
        "input_valid": False,
        "materialization_complete": False,
        "draft_id": None,
        "period": None,
        "expected_snapshot_count": 0,
        "snapshot_count": 0,
        "snapshot_loader_invocation_count": 0,
        "nested_loader_invocation_count": 0,
        "issue_count": 1,
        "issues": [
            {
                "stage": "input_validation.base_context",
                "path": "$",
                "code": "invalid_json",
                "message": "Snapshot-Materialisierung ist kein gueltiges JSON",
            }
        ],
        "snapshots": [],
        "context_values_consumed": False,
        "nested_loader_results_retained": False,
        "snapshot_loader_invocation_performed": False,
        "partial_results_returned": False,
        "writes_performed": False,
        "persistence_performed": False,
        "execution_ready": False,
        "execution_performed": False,
        "runner_invoked": False,
        "simulation_performed": False,
        "historical_full_equality_claim": False,
    }


def _run_control_queue_error_payload(message: str, issues: list[str] | None = None) -> dict[str, object]:
    return {
        "status": "error",
        "mode": "run_control_queue_enqueue",
        "message": message,
        "issues": issues or [message],
        "writes_performed": False,
        "execution_performed": False,
    }


def _run_control_queue_action_plan_unavailable_payload(
    metadata_source: dict[str, object],
    message: str,
    *,
    status: str = "warning",
) -> dict[str, object]:
    return {
        "status": status,
        "mode": "run_control_queue_action_plan",
        "schema_version": METADATA_SCHEMA_VERSION,
        "metadata_source": dict(metadata_source),
        "queue_count": 0,
        "actions": [],
        "issues": [
            {
                "code": "run_control_queue_action_plan_unavailable",
                "severity": status,
                "message": message,
                "queue_ids": [],
            }
        ],
        "writes_performed": False,
        "execution_performed": False,
    }


def _run_control_execution_result_error_payload(
    metadata_source: dict[str, object],
    message: str,
) -> dict[str, object]:
    return {
        "status": "error",
        "mode": "run_control_execution_result_store_show",
        "schema_version": METADATA_SCHEMA_VERSION,
        "metadata_source": dict(metadata_source),
        "message": message,
        "issues": [message],
        "writes_performed": False,
        "execution_performed": False,
        "adapter_started": False,
        "simulation_performed": False,
    }


def _run_control_execution_history_error_payload(
    metadata_source: dict[str, object],
    queue_id: str,
    message: str,
) -> dict[str, object]:
    return {
        "status": "error",
        "mode": "run_control_execution_history",
        "schema_version": METADATA_SCHEMA_VERSION,
        "metadata_source": dict(metadata_source),
        "queue_id": queue_id,
        "queue_status": "unknown",
        "attempt_count": 0,
        "attempts": [],
        "latest_attempt": None,
        "persisted_result_available": False,
        "persisted_at": None,
        "automatic_retry_enabled": False,
        "queue_worker_enabled": False,
        "message": message,
        "issues": [message],
        "writes_performed": False,
        "execution_performed": False,
        "adapter_started": False,
        "simulation_performed": False,
        "automatic_historical_rule_selection_performed": False,
        "historical_full_equality_claimed": False,
    }


def _run_control_execution_release_error_payload(message: str) -> dict[str, object]:
    return {
        "status": "error",
        "mode": "run_control_execution_release_check",
        "message": message,
        "issues": [message],
        "release_ready": False,
        "adapter_start_allowed": False,
        "adapter_started": False,
        "result_persisted": False,
        "writes_performed": False,
        "execution_performed": False,
        "simulation_performed": False,
        "automatic_historical_rule_selection_performed": False,
        "historical_full_equality_claimed": False,
    }


def _run_control_adapter_start_error_payload(
    message: str,
    *,
    adapter_started: bool = False,
    writes_performed: bool = False,
) -> dict[str, object]:
    return {
        "status": "error",
        "mode": "run_control_adapter_start",
        "message": message,
        "issues": [message],
        "adapter_started": adapter_started,
        "result_persisted": False,
        "writes_performed": writes_performed,
        "execution_performed": False,
        "simulation_performed": False,
        "automatic_historical_rule_selection_performed": False,
        "historical_full_equality_claimed": False,
    }


def create_app(
    frontend_dist: Path | None = None,
    metadata_repository: MetadataRepositoryReader | None = None,
    adapter_runner: AdapterRunner | None = None,
    candidate_effect_probe_runner: (
        StrategyExecutionCandidateEffectProbeRunner | None
    ) = None,
    period_chain_effect_probe_runner: (
        StrategyExecutionPeriodChainEffectProbeRunner | None
    ) = None,
) -> Any:
    dist_dir = frontend_dist or _frontend_dist_dir()
    metadata_db_path = _metadata_db_path()
    repository = metadata_repository or LazyWorkbenchMetadataRepository(metadata_db_path)
    effective_adapter_runner = adapter_runner or run_controlled_execution_adapter
    life_calculation_gate = BoundedSemaphore(1)
    health_calculation_gate = BoundedSemaphore(1)
    metadata_source = repository.metadata_source()
    if metadata_repository is not None:
        metadata_source = {**metadata_source, "injected": True}

    def health_payload() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "ims-workbench-api",
            "version": APP_VERSION,
            "frontend_available": (dist_dir / "index.html").is_file(),
        }

    def index_response() -> FileResponse | JSONResponse:
        index_file = dist_dir / "index.html"
        if index_file.is_file():
            return FileResponse(index_file)
        return JSONResponse(
            {
                "message": "IMS Workbench frontend has not been built yet.",
                "next_step": "Run npm.cmd install --prefix frontend and npm.cmd run build --prefix frontend.",
            },
            status_code=503,
        )

    def scenario_detail_response(scenario_id: str) -> JSONResponse:
        scenario = repository.get_scenario(scenario_id)
        if scenario is None:
            return JSONResponse(_not_found_payload("scenario", scenario_id), status_code=404)
        return JSONResponse(scenario)

    def run_detail_response(run_id: str) -> JSONResponse:
        run = repository.get_run(run_id)
        if run is None:
            return JSONResponse(_not_found_payload("run", run_id), status_code=404)
        return JSONResponse(run)

    def consistency_payload() -> dict[str, object]:
        return metadata_consistency_payload(
            repository.list_scenarios(),
            repository.list_runs(),
            metadata_capabilities(),
        )

    def queue_overview_payload() -> dict[str, object]:
        return run_control_queue_overview_payload(metadata_source)

    def queue_detail_response(queue_id: str) -> JSONResponse:
        detail = run_control_queue_detail_payload(metadata_source, queue_id)
        if detail is None:
            return JSONResponse(_not_found_payload("run_control_queue", queue_id), status_code=404)
        return JSONResponse(detail)

    def queue_action_plan_payload(queue_id: str | None = None) -> dict[str, object]:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get("path"):
            return _run_control_queue_action_plan_unavailable_payload(
                metadata_source,
                "run control queue action plan requires an explicit SQLite metadata source",
            )
        try:
            return build_run_control_queue_action_plan(
                Path(str(metadata_source["path"])),
                queue_id=queue_id,
            ).to_dict()
        except MetadataImportError as exc:
            return _run_control_queue_action_plan_unavailable_payload(
                metadata_source,
                str(exc),
                status="error",
            )

    def queue_action_plan_response(request: Request) -> JSONResponse:
        queue_id = request.query_params.get("queue_id")
        return JSONResponse(queue_action_plan_payload(queue_id if queue_id else None))

    def run_control_core_diagnostics_bridge_payload(queue_id: str | None = None) -> dict[str, object]:
        return build_run_control_core_diagnostics_bridge(
            queue_action_plan_payload(queue_id),
            _core_validation_overview_payload(),
        ).to_dict()

    def run_control_core_diagnostics_bridge_response(request: Request) -> JSONResponse:
        queue_id = request.query_params.get("queue_id")
        return JSONResponse(run_control_core_diagnostics_bridge_payload(queue_id if queue_id else None))

    def execution_result_response(queue_id: str) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get("path"):
            return JSONResponse(
                _run_control_execution_result_error_payload(
                    metadata_source,
                    "run control execution result requires an explicit SQLite metadata source",
                ),
                status_code=404,
            )
        try:
            result = get_run_control_execution_result(
                queue_id,
                db_path=Path(str(metadata_source["path"])),
            ).to_dict()
        except MetadataImportError as exc:
            message = str(exc)
            if "no such table: run_control_execution_results" in message:
                message = f"run control execution result not found: {queue_id}"
            return JSONResponse(
                _run_control_execution_result_error_payload(metadata_source, message),
                status_code=404,
            )
        return JSONResponse(result)

    def execution_history_response(queue_id: str) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get("path"):
            return JSONResponse(
                _run_control_execution_history_error_payload(
                    metadata_source,
                    queue_id,
                    "run control execution history requires an explicit SQLite metadata source",
                ),
                status_code=404,
            )
        try:
            result = get_run_control_execution_history(
                queue_id,
                db_path=Path(str(metadata_source["path"])),
            ).to_dict()
        except MetadataImportError as exc:
            return JSONResponse(
                _run_control_execution_history_error_payload(
                    metadata_source,
                    queue_id,
                    str(exc),
                ),
                status_code=404,
            )
        result["metadata_source"] = dict(metadata_source)
        return JSONResponse(result)

    def preflight_payload(run_id: str) -> dict[str, object]:
        return preflight_run_control_from_repository(run_id, repository).to_dict()

    async def dry_run_response(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _run_control_dry_run_error_payload("run control dry-run JSON is invalid"),
                status_code=400,
            )
        try:
            return JSONResponse(dry_run_run_control_request_payload(payload, repository))
        except MetadataImportError as exc:
            return JSONResponse(_run_control_dry_run_error_payload(str(exc)), status_code=400)

    async def strategy_assignment_draft_validation_response(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _strategy_assignment_draft_invalid_json_payload(),
                status_code=400,
            )
        return JSONResponse(validate_strategy_assignment_draft(payload).to_dict())

    async def sector_strategy_plan_validation_response(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(sector_strategy_plan_invalid_json_payload(), status_code=400)
        return JSONResponse(validate_sector_strategy_plan(payload).to_dict())

    async def insurer_balance_response(request: Request, *, workbook: bool = False) -> JSONResponse | Response:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                {"status": "error", "code": "invalid_json", "partial_result_returned": False},
                status_code=400,
            )
        report = build_insurer_balance(payload)
        result = report.to_dict()
        if not result["valid"]:
            return JSONResponse(result, status_code=422, headers={"Cache-Control": "no-store"})
        digest = result["content_digest"]
        assert type(digest) is str
        etag = f'"{digest}"'
        if workbook:
            expected = request.headers.get("if-match")
            if expected is None:
                return JSONResponse(
                    {"status": "error", "code": "if_match_required", "partial_result_returned": False},
                    status_code=428,
                )
            if expected != etag:
                return JSONResponse(
                    {"status": "error", "code": "balance_digest_mismatch", "partial_result_returned": False},
                    status_code=409,
                )
            return Response(
                build_insurer_balance_workbook(report),
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={
                    "Content-Disposition": f'attachment; filename="ims-modellbilanz-vu-{report.insurer_id}.xlsx"',
                    "Cache-Control": "no-store",
                    "ETag": etag,
                },
            )
        return JSONResponse(result, headers={"Cache-Control": "no-store", "ETag": etag})

    async def insurer_balance_workbook_response(request: Request) -> JSONResponse | Response:
        return await insurer_balance_response(request, workbook=True)

    async def four_sector_balance_response(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                {"status": "error", "code": "invalid_json", "partial_result_returned": False},
                status_code=400,
                headers={"Cache-Control": "no-store"},
            )
        result = build_four_sector_balance(payload).to_dict()
        if not result["valid"]:
            return JSONResponse(result, status_code=422, headers={"Cache-Control": "no-store"})
        return JSONResponse(
            result,
            headers={"Cache-Control": "no-store", "ETag": f'"{result["content_digest"]}"'},
        )

    async def solvency_model_balance_response(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                {"status": "error", "code": "invalid_json", "partial_result_returned": False},
                status_code=400,
                headers={"Cache-Control": "no-store"},
            )
        result = build_solvency_model_balance(payload).to_dict()
        if not result["valid"]:
            return JSONResponse(result, status_code=422, headers={"Cache-Control": "no-store"})
        return JSONResponse(
            result,
            headers={"Cache-Control": "no-store", "ETag": f'"{result["content_digest"]}"'},
        )

    async def solvency_scenario_shocks_response(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                {"status": "error", "code": "invalid_json", "partial_result_returned": False},
                status_code=400,
                headers={"Cache-Control": "no-store"},
            )
        result = build_solvency_scenario_shocks(payload).to_dict()
        if not result["valid"]:
            return JSONResponse(result, status_code=422, headers={"Cache-Control": "no-store"})
        return JSONResponse(
            result,
            headers={"Cache-Control": "no-store", "ETag": f'"{result["content_digest"]}"'},
        )

    async def solvency_risk_modules_response(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                {"status": "error", "code": "invalid_json", "partial_result_returned": False},
                status_code=400,
                headers={"Cache-Control": "no-store"},
            )
        result = build_solvency_risk_modules(payload).to_dict()
        if not result["valid"]:
            return JSONResponse(result, status_code=422, headers={"Cache-Control": "no-store"})
        return JSONResponse(
            result,
            headers={"Cache-Control": "no-store", "ETag": f'"{result["content_digest"]}"'},
        )

    async def solvency_risk_aggregation_response(request: Request) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                {"status": "error", "code": "invalid_json", "partial_result_returned": False},
                status_code=400,
                headers={"Cache-Control": "no-store"},
            )
        result = build_solvency_risk_aggregation(payload).to_dict()
        if not result["valid"]:
            return JSONResponse(result, status_code=422, headers={"Cache-Control": "no-store"})
        return JSONResponse(
            result,
            headers={"Cache-Control": "no-store", "ETag": f'"{result["content_digest"]}"'},
        )

    async def solvency_capital_readiness_response(
        request: Request, *, workbook: bool = False,
    ) -> JSONResponse | Response:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                {"status": "error", "code": "invalid_json", "partial_result_returned": False},
                status_code=400,
                headers={"Cache-Control": "no-store"},
            )
        result = build_solvency_capital_readiness(payload).to_dict()
        if not result["valid"]:
            return JSONResponse(result, status_code=422, headers={"Cache-Control": "no-store"})
        if workbook:
            aggregation_input = payload["solvency_risk_aggregation_input"]
            balance_input = (
                aggregation_input["solvency_risk_modules_input"]
                ["solvency_scenario_shocks_input"]["solvency_model_balance_input"]
            )
            balance = build_solvency_model_balance(balance_input).to_dict()
            aggregation = build_solvency_risk_aggregation(aggregation_input).to_dict()
            contents = build_solvency_capital_workbook(payload, result, balance, aggregation)
            return Response(
                contents,
                media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={
                    "Cache-Control": "no-store",
                    "ETag": f'"{result["content_digest"]}"',
                    "Content-Disposition": (
                        'attachment; filename="ims-kapital-modell-vu-'
                        f'{result["insurer_id"]}-p-{result["checkpoint"]["model_period"]}.xlsx"'
                    ),
                },
            )
        return JSONResponse(
            result,
            headers={"Cache-Control": "no-store", "ETag": f'"{result["content_digest"]}"'},
        )

    async def solvency_capital_workbook_response(request: Request) -> JSONResponse | Response:
        return await solvency_capital_readiness_response(request, workbook=True)

    def life_error(exc: LifeResultError) -> JSONResponse:
        return JSONResponse(
            {"status": "error", "code": exc.code, "partial_result_returned": False},
            status_code=exc.status_code,
            headers={"Cache-Control": "no-store"},
        )

    def life_storage_path() -> Path:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get("path"):
            raise LifeResultError("explicit_sqlite_storage_required", 503)
        return Path(str(metadata_source["path"]))

    async def life_payload(request: Request) -> object:
        size = request.headers.get("content-length")
        if size is not None and size.isdigit() and int(size) > 8_000_000:
            raise LifeResultError("life_request_too_large", 413)
        raw = await request.body()
        if len(raw) > 8_000_000:
            raise LifeResultError("life_request_too_large", 413)
        try:
            return await request.json()
        except (ValueError, UnicodeDecodeError) as exc:
            raise LifeResultError("invalid_json", 400) from exc

    async def calculate_life(value: object) -> dict:
        if not life_calculation_gate.acquire(blocking=False):
            raise LifeResultError("life_calculation_busy", 429)
        cancellation = Event()

        def worker() -> dict:
            try:
                return run_life_policy_period_chain(
                    value, should_cancel=cancellation.is_set,
                ).to_dict()
            finally:
                life_calculation_gate.release()

        task = asyncio.create_task(asyncio.to_thread(worker))
        task.add_done_callback(lambda finished: finished.exception() if not finished.cancelled() else None)
        try:
            return await asyncio.wait_for(
                asyncio.shield(task), timeout=LIFE_API_TIMEOUT_SECONDS,
            )
        except TimeoutError as exc:
            cancellation.set()
            raise LifeResultError("life_calculation_timeout", 504) from exc
        except asyncio.CancelledError:
            cancellation.set()
            raise

    async def life_preview_response(request: Request) -> JSONResponse:
        try:
            value = await life_payload(request)
            report = await calculate_life(value)
            if not report["valid"]:
                return JSONResponse(report, status_code=422, headers={"Cache-Control": "no-store"})
            input_digest = life_result_digest(value)
            result_digest = life_result_digest(report)
            return JSONResponse({
                "status": "ok", "valid": True, "input_digest": input_digest,
                "result_digest": result_digest, "report": report,
                "writes_performed": False,
            }, headers={"Cache-Control": "no-store", "ETag": f'"{result_digest}"'})
        except LifeResultError as exc:
            return life_error(exc)

    async def life_start_response(request: Request) -> JSONResponse:
        try:
            value = await life_payload(request)
            parsed = parse_life_result_start(value)
            path = life_storage_path()
            replay = await asyncio.to_thread(replay_life_result, path, parsed)
            if replay is not None:
                return JSONResponse(replay, headers={"Cache-Control": "no-store", "ETag": f'"{replay["result_digest"]}"'})
            report = await calculate_life(parsed["life_chain_input"])
            if not report["valid"]:
                return JSONResponse(report, status_code=422, headers={"Cache-Control": "no-store"})
            record = await asyncio.to_thread(persist_life_result, path, parsed, report)
            return JSONResponse(record, headers={"Cache-Control": "no-store", "ETag": f'"{record["result_digest"]}"'})
        except LifeResultError as exc:
            return life_error(exc)

    async def life_result_response(request: Request, result_id: str, *, workbook: bool = False) -> JSONResponse | Response:
        try:
            record = await asyncio.to_thread(get_life_result, life_storage_path(), result_id)
            etag = f'"{record["result_digest"]}"'
            if workbook:
                expected = request.headers.get("if-match")
                if expected is None:
                    raise LifeResultError("if_match_required", 428)
                if expected != etag:
                    raise LifeResultError("life_result_digest_mismatch", 409)
                content = await asyncio.to_thread(build_life_result_workbook, record)
                return Response(
                    content,
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={
                        "Content-Disposition": f'attachment; filename="ims-leben-{result_id}.xlsx"',
                        "Cache-Control": "no-store", "ETag": etag,
                    },
                )
            return JSONResponse(record, headers={"Cache-Control": "no-store", "ETag": etag})
        except LifeResultError as exc:
            return life_error(exc)

    async def life_result_json_response(request: Request) -> JSONResponse | Response:
        return await life_result_response(request, request.path_params["result_id"])

    async def life_result_xlsx_response(request: Request) -> JSONResponse | Response:
        return await life_result_response(request, request.path_params["result_id"], workbook=True)

    async def life_results_response(request: Request) -> JSONResponse:
        try:
            result = await asyncio.to_thread(list_life_results, life_storage_path())
            return JSONResponse(result, headers={"Cache-Control": "no-store"})
        except LifeResultError as exc:
            return life_error(exc)

    def health_result_error(exc: HealthResultError) -> JSONResponse:
        return JSONResponse(
            {"status": "error", "code": exc.code, "partial_result_returned": False},
            status_code=exc.status_code,
            headers={"Cache-Control": "no-store"},
        )

    def health_result_storage_path() -> Path:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get("path"):
            raise HealthResultError("explicit_sqlite_storage_required", 503)
        return Path(str(metadata_source["path"]))

    async def health_result_payload(request: Request) -> object:
        size = request.headers.get("content-length")
        if size is not None and size.isdigit() and int(size) > 2_000_000:
            raise HealthResultError("health_request_too_large", 413)
        raw = await request.body()
        if len(raw) > 2_000_000:
            raise HealthResultError("health_request_too_large", 413)
        try:
            return await request.json()
        except (ValueError, UnicodeDecodeError) as exc:
            raise HealthResultError("invalid_json", 400) from exc

    async def calculate_health(value: object) -> dict:
        if not health_calculation_gate.acquire(blocking=False):
            raise HealthResultError("health_calculation_busy", 429)
        cancellation = Event()

        def worker() -> dict:
            try:
                return run_health_period_chain(
                    value, should_cancel=cancellation.is_set,
                ).to_dict()
            finally:
                health_calculation_gate.release()

        task = asyncio.create_task(asyncio.to_thread(worker))
        task.add_done_callback(lambda finished: finished.exception() if not finished.cancelled() else None)
        try:
            return await asyncio.wait_for(
                asyncio.shield(task), timeout=HEALTH_API_TIMEOUT_SECONDS,
            )
        except TimeoutError as exc:
            cancellation.set()
            raise HealthResultError("health_calculation_timeout", 504) from exc
        except asyncio.CancelledError:
            cancellation.set()
            raise

    async def health_preview_response(request: Request) -> JSONResponse:
        try:
            value = await health_result_payload(request)
            report = await calculate_health(value)
            if not report["valid"]:
                return JSONResponse(report, status_code=422, headers={"Cache-Control": "no-store"})
            input_digest = health_result_digest(value)
            result_digest = health_result_digest(report)
            return JSONResponse({
                "status": "ok", "valid": True,
                "input_digest": input_digest, "result_digest": result_digest,
                "report": report, "writes_performed": False,
            }, headers={"Cache-Control": "no-store", "ETag": f'"{result_digest}"'})
        except HealthResultError as exc:
            return health_result_error(exc)

    async def health_start_response(request: Request) -> JSONResponse:
        try:
            value = await health_result_payload(request)
            parsed = parse_health_result_start(value)
            path = health_result_storage_path()
            replay = await asyncio.to_thread(replay_health_result, path, parsed)
            if replay is not None:
                return JSONResponse(replay, headers={"Cache-Control": "no-store", "ETag": f'"{replay["result_digest"]}"'})
            report = await calculate_health(parsed["health_chain_input"])
            if not report["valid"]:
                return JSONResponse(report, status_code=422, headers={"Cache-Control": "no-store"})
            record = await asyncio.to_thread(persist_health_result, path, parsed, report)
            return JSONResponse(record, headers={"Cache-Control": "no-store", "ETag": f'"{record["result_digest"]}"'})
        except HealthResultError as exc:
            return health_result_error(exc)

    async def health_result_response(
        request: Request, result_id: str, *, export: str | None = None,
    ) -> JSONResponse | Response:
        try:
            record = await asyncio.to_thread(
                get_health_result, health_result_storage_path(), result_id,
            )
            etag = f'"{record["result_digest"]}"'
            if export is None:
                return JSONResponse(record, headers={"Cache-Control": "no-store", "ETag": etag})
            expected = request.headers.get("if-match")
            if expected is None:
                raise HealthResultError("if_match_required", 428)
            if expected != etag:
                raise HealthResultError("health_result_digest_mismatch", 409)
            builder, media_type = {
                "csv": (build_health_result_csv, "text/csv; charset=utf-8"),
                "json": (build_health_result_json, "application/json"),
                "xlsx": (
                    build_health_result_workbook,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                ),
            }[export]
            content = await asyncio.to_thread(builder, record)
            return Response(
                content, media_type=media_type,
                headers={
                    "Content-Disposition": f'attachment; filename="ims-kranken-{result_id}.{export}"',
                    "Cache-Control": "no-store", "ETag": etag,
                },
            )
        except HealthResultError as exc:
            return health_result_error(exc)

    async def health_result_json_response(request: Request) -> JSONResponse | Response:
        return await health_result_response(request, request.path_params["result_id"])

    async def health_result_csv_response(request: Request) -> JSONResponse | Response:
        return await health_result_response(request, request.path_params["result_id"], export="csv")

    async def health_result_export_json_response(request: Request) -> JSONResponse | Response:
        return await health_result_response(request, request.path_params["result_id"], export="json")

    async def health_result_xlsx_response(request: Request) -> JSONResponse | Response:
        return await health_result_response(request, request.path_params["result_id"], export="xlsx")

    async def health_results_response(request: Request) -> JSONResponse:
        try:
            result = await asyncio.to_thread(
                list_health_results, health_result_storage_path(),
            )
            return JSONResponse(result, headers={"Cache-Control": "no-store"})
        except HealthResultError as exc:
            return health_result_error(exc)

    async def strategy_assignment_snapshot_translation_response(
        request: Request,
    ) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _strategy_assignment_snapshot_translation_invalid_json_payload(),
                status_code=400,
            )
        return JSONResponse(translate_strategy_assignment_draft(payload).to_dict())

    async def strategy_assignment_snapshot_context_validation_response(
        request: Request,
    ) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _strategy_assignment_snapshot_context_invalid_json_payload(),
                status_code=400,
            )
        return JSONResponse(
            validate_strategy_assignment_snapshot_context(payload).to_dict()
        )

    async def strategy_assignment_snapshot_materialization_validation_response(
        request: Request,
    ) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _strategy_assignment_snapshot_materialization_validation_invalid_json_payload(),
                status_code=400,
            )
        return JSONResponse(
            validate_strategy_assignment_snapshot_materialization_input(
                payload
            ).to_dict()
        )

    async def strategy_assignment_vu_snapshot_materialization_validation_response(
        request: Request,
    ) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _strategy_assignment_vu_snapshot_materialization_validation_invalid_json_payload(),
                status_code=400,
            )
        return JSONResponse(
            validate_strategy_assignment_vu_snapshot_materialization_input(
                payload
            ).to_dict()
        )

    async def strategy_assignment_vu_snapshot_state_validation_response(
        request: Request,
    ) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _strategy_assignment_vu_snapshot_state_validation_invalid_json_payload(),
                status_code=400,
            )
        return JSONResponse(
            validate_strategy_assignment_vu_snapshot_state(payload).to_dict()
        )

    async def strategy_execution_candidate_validation_response(
        request: Request,
    ) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _strategy_execution_candidate_validation_invalid_json_payload(),
                status_code=400,
            )
        return JSONResponse(
            validate_strategy_execution_candidate_input(payload).to_dict()
        )

    async def strategy_execution_period_chain_validation_response(
        request: Request,
    ) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _strategy_execution_period_chain_validation_invalid_json_payload(),
                status_code=400,
            )
        return JSONResponse(
            validate_strategy_execution_period_chain_input(payload).to_dict()
        )

    async def strategy_execution_period_chain_resolution_response(
        request: Request,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_period_chain_resolution_error_payload(
                    "explicit_sqlite_store_required",
                    "Periodenketten-Aufloesung erfordert eine explizite SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                strategy_execution_period_chain_resolution_error_payload(
                    "invalid_json",
                    "Periodenketten-Eingang ist kein gueltiges JSON",
                ),
                status_code=400,
            )
        report = resolve_strategy_execution_period_chain_input(
            payload,
            db_path=Path(str(metadata_source["path"])),
        )
        issue_codes = {issue.code for issue in report.issues}
        if report.resolution_ready or not report.input_validated:
            status_code = 200
        elif issue_codes & {"candidate_not_found", "candidate_store_missing"}:
            status_code = 404
        else:
            status_code = 409
        return JSONResponse(report.to_dict(), status_code=status_code)

    async def strategy_execution_period_chain_build_response(
        request: Request,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_period_chain_build_error_payload(
                    "explicit_sqlite_store_required",
                    "Periodenketten-Bau erfordert eine explizite SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                strategy_execution_period_chain_build_error_payload(
                    "invalid_json",
                    "Periodenketten-Eingang ist kein gueltiges JSON",
                ),
                status_code=400,
            )
        report = build_strategy_execution_period_chain(
            payload,
            db_path=Path(str(metadata_source["path"])),
        )
        issue_codes = {issue.code for issue in report.issues}
        if report.build_complete or not report.input_validated:
            status_code = 200
        elif issue_codes & {"candidate_not_found", "candidate_store_missing"}:
            status_code = 404
        else:
            status_code = 409
        return JSONResponse(report.to_dict(), status_code=status_code)

    async def strategy_execution_five_period_chain_build_response(
        request: Request,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_five_period_chain_build_error_payload(
                    "explicit_sqlite_store_required",
                    "Fuenf-Perioden-Bau erfordert eine explizite "
                    "SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                strategy_execution_five_period_chain_build_error_payload(
                    "invalid_json",
                    "Fuenf-Perioden-Eingang ist kein gueltiges JSON",
                ),
                status_code=400,
            )
        report = build_strategy_execution_five_period_chain(
            payload,
            db_path=Path(str(metadata_source["path"])),
        )
        issue_codes = {issue.code for issue in report.issues}
        if report.build_complete or not report.input_validated:
            status_code = 200
        elif issue_codes & {"candidate_not_found", "candidate_store_missing"}:
            status_code = 404
        else:
            status_code = 409
        return JSONResponse(report.to_dict(), status_code=status_code)

    async def strategy_execution_period_chain_store_response(
        request: Request,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_period_chain_store_error_payload(
                    "explicit_sqlite_store_required",
                    "Kettenspeicherung erfordert eine explizite SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                strategy_execution_period_chain_store_error_payload(
                    "invalid_json",
                    "Kettenspeicher-Request ist kein gueltiges JSON",
                ),
                status_code=400,
            )
        try:
            result = persist_strategy_execution_period_chain(
                payload,
                db_path=Path(str(metadata_source["path"])),
            )
        except StrategyExecutionPeriodChainStoreError as exc:
            request_errors = {
                "store_request_object_required",
                "store_request_fields_missing",
                "store_request_fields_unknown",
                "store_request_schema_version_mismatch",
                "storage_release_required",
                "period_chain_input_object_required",
                "expected_content_digest_required",
                "expected_content_digest_invalid",
                "expected_chain_id_required",
                "expected_chain_identity_mismatch",
                "stored_at_required",
                "stored_at_invalid",
                "stored_at_timezone_required",
            }
            return JSONResponse(
                strategy_execution_period_chain_store_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=400 if exc.code in request_errors else 409,
            )
        return JSONResponse(
            result.to_dict(),
            status_code=200 if result.replayed else 201,
        )

    def strategy_execution_period_chain_read_response(
        chain_id: str,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_period_chain_store_error_payload(
                    "explicit_sqlite_store_required",
                    "Kettenabruf erfordert eine explizite SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            result = get_strategy_execution_period_chain(
                chain_id,
                db_path=Path(str(metadata_source["path"])),
            )
        except StrategyExecutionPeriodChainStoreError as exc:
            status_code = 404 if exc.code in {
                "period_chain_not_found",
                "period_chain_store_missing",
            } else 409
            return JSONResponse(
                strategy_execution_period_chain_store_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=status_code,
            )
        return JSONResponse(result.to_dict())

    def strategy_execution_period_chain_overview_response() -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_period_chain_overview_unavailable_payload(
                    storage_kind=str(metadata_source.get("storage_kind", "memory")),
                    configured=bool(metadata_source.get("configured", False)),
                )
            )
        try:
            result = list_strategy_execution_period_chains(
                db_path=Path(str(metadata_source["path"])),
            )
        except StrategyExecutionPeriodChainStoreError as exc:
            return JSONResponse(
                _strategy_execution_period_chain_overview_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=409,
            )
        return JSONResponse(result.to_dict())

    async def strategy_execution_candidate_build_response(
        request: Request,
    ) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _strategy_execution_candidate_build_invalid_json_payload(),
                status_code=400,
            )
        return JSONResponse(
            build_strategy_execution_candidate(
                payload,
                profiles=build_default_strategy_execution_scenario_profiles(),
                trusted_profile_root=strategy_execution_scenario_profile_root(),
            ).to_dict()
        )

    async def strategy_execution_candidate_store_response(
        request: Request,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                _strategy_execution_candidate_store_error_payload(
                    "explicit_sqlite_store_required",
                    "Kandidatenspeicherung erfordert eine explizite SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _strategy_execution_candidate_store_error_payload(
                    "invalid_json",
                    "Kandidatenspeicher-Eingang ist kein gueltiges JSON",
                ),
                status_code=400,
            )
        try:
            result = persist_strategy_execution_candidate(
                payload,
                db_path=Path(str(metadata_source["path"])),
                profiles=build_default_strategy_execution_scenario_profiles(),
                trusted_profile_root=strategy_execution_scenario_profile_root(),
            )
        except StrategyExecutionCandidateStoreError as exc:
            return JSONResponse(
                _strategy_execution_candidate_store_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=409,
            )
        return JSONResponse(
            result.to_dict(),
            status_code=200 if result.replayed else 201,
        )

    def strategy_execution_candidate_overview_response() -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_candidate_overview_unavailable_payload(
                    storage_kind=str(metadata_source.get("storage_kind", "memory")),
                    configured=bool(metadata_source.get("configured", False)),
                )
            )
        try:
            result = list_strategy_execution_candidates(
                db_path=Path(str(metadata_source["path"])),
            )
        except StrategyExecutionCandidateStoreError as exc:
            return JSONResponse(
                _strategy_execution_candidate_overview_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=409,
            )
        return JSONResponse(result.to_dict())

    def strategy_execution_candidate_read_response(
        candidate_id: str,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                _strategy_execution_candidate_store_error_payload(
                    "explicit_sqlite_store_required",
                    "Kandidatenabruf erfordert eine explizite SQLite-Metadatenquelle",
                ),
                status_code=404,
            )
        try:
            result = get_strategy_execution_candidate(
                candidate_id,
                db_path=Path(str(metadata_source["path"])),
            )
        except StrategyExecutionCandidateStoreError as exc:
            status_code = 404 if exc.code == "candidate_not_found" else 409
            return JSONResponse(
                _strategy_execution_candidate_store_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=status_code,
            )
        return JSONResponse(result.to_dict())

    async def strategy_execution_candidate_run_control_response(
        request: Request,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_candidate_run_control_error_payload(
                    "explicit_sqlite_store_required",
                    "Run-Control-Kandidatenpruefung erfordert eine explizite SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                strategy_execution_candidate_run_control_error_payload(
                    "invalid_json",
                    "Run-Control-Kandidateneingang ist kein gueltiges JSON",
                ),
                status_code=400,
            )
        try:
            parsed = parse_strategy_execution_candidate_run_control_request(payload)
        except StrategyExecutionCandidateRunControlError as exc:
            return JSONResponse(
                strategy_execution_candidate_run_control_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=400,
            )
        result = check_strategy_execution_candidate_run_control_release(
            parsed,
            db_path=Path(str(metadata_source["path"])),
        )
        if result.release_ready:
            status_code = 200
        elif any(issue["code"] == "candidate_not_found" for issue in result.issues):
            status_code = 404
        else:
            status_code = 409
        return JSONResponse(result.to_dict(), status_code=status_code)

    async def strategy_execution_period_chain_run_control_response(
        request: Request,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_period_chain_run_control_error_payload(
                    "explicit_sqlite_store_required",
                    "Run-Control-Kettenpruefung erfordert eine explizite "
                    "SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                strategy_execution_period_chain_run_control_error_payload(
                    "invalid_json",
                    "Run-Control-Ketteneingang ist kein gueltiges JSON",
                ),
                status_code=400,
            )
        try:
            parsed = parse_strategy_execution_period_chain_run_control_request(
                payload
            )
        except StrategyExecutionPeriodChainRunControlError as exc:
            return JSONResponse(
                strategy_execution_period_chain_run_control_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=400,
            )
        result = check_strategy_execution_period_chain_run_control_release(
            parsed,
            db_path=Path(str(metadata_source["path"])),
        )
        if result.release_ready:
            status_code = 200
        elif any(
            issue["code"]
            in {"period_chain_not_found", "period_chain_store_missing"}
            for issue in result.issues
        ):
            status_code = 404
        else:
            status_code = 409
        return JSONResponse(result.to_dict(), status_code=status_code)

    async def strategy_execution_period_chain_effect_probe_response(
        request: Request,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_period_chain_effect_probe_error_payload(
                    "explicit_sqlite_store_required",
                    "Zwei-Perioden-Wirkungsprobe erfordert eine explizite "
                    "SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                strategy_execution_period_chain_effect_probe_error_payload(
                    "invalid_json",
                    "Zwei-Perioden-Wirkungsprobe ist kein gueltiges JSON",
                ),
                status_code=400,
            )
        try:
            parsed = parse_strategy_execution_period_chain_effect_probe_request(
                payload
            )
        except StrategyExecutionPeriodChainEffectProbeError as exc:
            return JSONResponse(
                strategy_execution_period_chain_effect_probe_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=400,
            )
        try:
            result = run_strategy_execution_period_chain_effect_probe(
                parsed,
                db_path=Path(str(metadata_source["path"])),
                runner=period_chain_effect_probe_runner,
            )
        except StrategyExecutionPeriodChainEffectProbeError as exc:
            return JSONResponse(
                strategy_execution_period_chain_effect_probe_error_payload(
                    exc.code,
                    str(exc),
                    runner_invocation_count=exc.runner_invocation_count,
                    carryover_invocation_count=exc.carryover_invocation_count,
                    candidate_reverified_count=exc.candidate_reverified_count,
                    release_check=exc.release_check,
                ),
                status_code=409,
            )
        if result.execution_performed:
            status_code = 200
        elif any(
            issue["code"]
            in {"period_chain_not_found", "period_chain_store_missing"}
            for issue in result.release_check.issues
        ):
            status_code = 404
        else:
            status_code = 409
        return JSONResponse(result.to_dict(), status_code=status_code)

    async def strategy_execution_extended_probe_response(
        request: Request,
        *,
        bundle: bool = False,
    ) -> JSONResponse | Response:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                {"status": "blocked", "code": "explicit_sqlite_store_required"},
                status_code=400,
            )
        try:
            parsed = parse_extended_probe_request(await request.json())
        except ValueError as exc:
            return JSONResponse(
                {
                    "status": "blocked",
                    "code": getattr(exc, "code", "invalid_json"),
                    "message": str(exc),
                },
                status_code=400,
            )
        if bundle and (
            parsed.schema_version != EXTENDED_PROBE_REQUEST_VERSION
            or parsed.period_chain_input["max_periods"] != 100
        ):
            return JSONResponse(
                {"status": "blocked", "code": "bundle_horizon_not_released"},
                status_code=400,
            )
        try:
            result = await asyncio.to_thread(
                run_extended_probe, parsed, db_path=Path(str(metadata_source["path"]))
            )
        except ExtendedProbeError as exc:
            return JSONResponse(
                {
                    "status": "blocked",
                    "code": exc.code,
                    "message": str(exc),
                    "partial_result_returned": False,
                },
                status_code=409,
            )
        if bundle:
            expected = request.headers.get("if-match")
            if expected is not None and expected != f'"{result["effect_digest"]}"':
                return JSONResponse(
                    {"status": "blocked", "code": "effect_digest_mismatch",
                     "partial_result_returned": False},
                    status_code=409,
                )
            try:
                content = build_result_bundle(result)
            except ResultBundleError as exc:
                return JSONResponse(
                    {"status": "blocked", "code": exc.code,
                     "message": str(exc), "partial_result_returned": False},
                    status_code=409,
                )
            return Response(
                content,
                media_type="application/zip",
                headers={"Content-Disposition": 'attachment; filename="ims-100-perioden.zip"',
                         "Cache-Control": "no-store",
                         "ETag": f'"{result["effect_digest"]}"'},
            )
        return JSONResponse(result)

    async def strategy_execution_result_bundle_response(
        request: Request,
    ) -> JSONResponse | Response:
        return await strategy_execution_extended_probe_response(request, bundle=True)

    def strategy_execution_hundred_period_workbench_contract() -> dict[str, object]:
        return {
            "schema_version": "ims.strategy-execution-hundred-period-workbench.v1",
            "request_schema_version": EXTENDED_PROBE_REQUEST_VERSION,
            "release_request_schema_version": (
                STRATEGY_EXECUTION_PERIOD_CHAIN_RUN_CONTROL_REQUEST_VERSION
            ),
            "effect_probe_endpoint": (
                "/api/run-control/strategy-period-chain-extended-effect-probe"
            ),
            "bundle_endpoint": (
                "/api/run-control/strategy-period-chain-extended-result-bundle"
            ),
            "period_count": 100,
            "stored_five_period_baseline_required": True,
            "explicit_release_required": True,
            "bundle_if_match_supported": True,
            "result_persisted": False,
            "automatic_retry_enabled": False,
            "historical_full_equality_claim": False,
        }

    async def strategy_execution_five_period_effect_probe_response(
        request: Request,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_five_period_effect_probe_error_payload(
                    "explicit_sqlite_store_required",
                    "Fuenf-Perioden-Wirkungsprobe erfordert eine explizite "
                    "SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                strategy_execution_five_period_effect_probe_error_payload(
                    "invalid_json",
                    "Fuenf-Perioden-Wirkungsprobe ist kein gueltiges JSON",
                ),
                status_code=400,
            )
        try:
            parsed = parse_strategy_execution_five_period_effect_probe_request(
                payload
            )
        except StrategyExecutionFivePeriodEffectProbeError as exc:
            return JSONResponse(
                strategy_execution_five_period_effect_probe_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=400,
            )
        try:
            result = run_strategy_execution_five_period_effect_probe(
                parsed,
                db_path=Path(str(metadata_source["path"])),
                runner=period_chain_effect_probe_runner,
            )
        except StrategyExecutionFivePeriodEffectProbeError as exc:
            missing_codes = {
                "candidate_not_found",
                "candidate_store_missing",
                "period_chain_not_found",
                "period_chain_store_missing",
                "prefix_baseline_result_missing",
            }
            return JSONResponse(
                strategy_execution_five_period_effect_probe_error_payload(
                    exc.code,
                    str(exc),
                    runner_invocation_count=exc.runner_invocation_count,
                    carryover_invocation_count=exc.carryover_invocation_count,
                    candidate_reverified_count=exc.candidate_reverified_count,
                    prefix_baseline_verified=exc.prefix_baseline_verified,
                ),
                status_code=404 if exc.code in missing_codes else 409,
            )
        return JSONResponse(result.to_dict())

    async def strategy_execution_period_chain_effect_probe_start_response(
        request: Request,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_period_chain_effect_probe_start_error_payload(
                    "explicit_sqlite_store_required",
                    "Zwei-Perioden-Start erfordert eine explizite "
                    "SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                strategy_execution_period_chain_effect_probe_start_error_payload(
                    "invalid_json",
                    "Zwei-Perioden-Start ist kein gueltiges JSON",
                ),
                status_code=400,
            )
        try:
            parsed = parse_strategy_execution_period_chain_effect_probe_request(
                payload
            )
        except StrategyExecutionPeriodChainEffectProbeError as exc:
            return JSONResponse(
                strategy_execution_period_chain_effect_probe_start_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=400,
            )
        try:
            result = start_strategy_execution_period_chain_effect_probe(
                parsed,
                db_path=Path(str(metadata_source["path"])),
                runner=period_chain_effect_probe_runner,
            )
        except StrategyExecutionPeriodChainEffectProbeStartError as exc:
            status_code = 404 if exc.code in {
                "period_chain_not_found",
                "period_chain_store_missing",
            } else 409
            return JSONResponse(
                strategy_execution_period_chain_effect_probe_start_error_payload(
                    exc.code,
                    str(exc),
                    chain_id=exc.chain_id,
                    attempt_id=exc.attempt_id,
                    release_check=exc.release_check,
                    runner_invocation_count=exc.runner_invocation_count,
                    carryover_invocation_count=exc.carryover_invocation_count,
                    candidate_reverified_count=exc.candidate_reverified_count,
                    writes_performed=exc.writes_performed,
                ),
                status_code=status_code,
            )
        return JSONResponse(
            result.to_dict(),
            status_code=200 if result.replayed else 201,
        )

    async def strategy_execution_five_period_effect_probe_start_response(
        request: Request,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_five_period_effect_probe_start_error_payload(
                    "explicit_sqlite_store_required",
                    "Fuenf-Perioden-Start erfordert eine explizite "
                    "SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                strategy_execution_five_period_effect_probe_start_error_payload(
                    "invalid_json",
                    "Fuenf-Perioden-Start ist kein gueltiges JSON",
                ),
                status_code=400,
            )
        try:
            parsed = parse_strategy_execution_five_period_effect_probe_start_request(
                payload
            )
        except StrategyExecutionFivePeriodEffectProbeStartError as exc:
            return JSONResponse(
                strategy_execution_five_period_effect_probe_start_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=400,
            )
        try:
            result = start_strategy_execution_five_period_effect_probe(
                parsed,
                db_path=Path(str(metadata_source["path"])),
                runner=period_chain_effect_probe_runner,
            )
        except StrategyExecutionFivePeriodEffectProbeStartError as exc:
            missing_codes = {
                "candidate_not_found",
                "candidate_store_missing",
                "period_chain_not_found",
                "period_chain_store_missing",
                "prefix_baseline_result_missing",
            }
            return JSONResponse(
                strategy_execution_five_period_effect_probe_start_error_payload(
                    exc.code,
                    str(exc),
                    chain_id=exc.chain_id,
                    attempt_id=exc.attempt_id,
                    runner_invocation_count=exc.runner_invocation_count,
                    carryover_invocation_count=exc.carryover_invocation_count,
                    candidate_reverified_count=exc.candidate_reverified_count,
                    prefix_baseline_verified=exc.prefix_baseline_verified,
                    period_chain_digest_reverified=(
                        exc.period_chain_digest_reverified
                    ),
                    writes_performed=exc.writes_performed,
                ),
                status_code=404 if exc.code in missing_codes else 409,
            )
        return JSONResponse(
            result.to_dict(),
            status_code=200 if result.replayed else 201,
        )

    def strategy_execution_five_period_effect_probe_result_response(
        chain_id: str,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_five_period_effect_probe_start_error_payload(
                    "explicit_sqlite_store_required",
                    "Fuenf-Perioden-Ergebnisanzeige erfordert eine explizite "
                    "SQLite-Metadatenquelle",
                    chain_id=chain_id,
                ),
                status_code=400,
            )
        try:
            result = get_strategy_execution_five_period_effect_probe_result(
                chain_id,
                db_path=Path(str(metadata_source["path"])),
            )
        except StrategyExecutionFivePeriodEffectProbeStartError as exc:
            return JSONResponse(
                strategy_execution_five_period_effect_probe_start_error_payload(
                    exc.code,
                    str(exc),
                    chain_id=exc.chain_id,
                ),
                status_code=409,
            )
        return JSONResponse(result.to_dict())

    def strategy_execution_five_period_effect_probe_history_response(
        chain_id: str,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_five_period_effect_probe_start_error_payload(
                    "explicit_sqlite_store_required",
                    "Fuenf-Perioden-Versuchsverlauf erfordert eine explizite "
                    "SQLite-Metadatenquelle",
                    chain_id=chain_id,
                ),
                status_code=400,
            )
        try:
            result = get_strategy_execution_five_period_effect_probe_history(
                chain_id,
                db_path=Path(str(metadata_source["path"])),
            )
        except StrategyExecutionFivePeriodEffectProbeStartError as exc:
            return JSONResponse(
                strategy_execution_five_period_effect_probe_start_error_payload(
                    exc.code,
                    str(exc),
                    chain_id=exc.chain_id,
                ),
                status_code=409,
            )
        return JSONResponse(result.to_dict())

    def strategy_execution_period_chain_effect_probe_result_response(
        chain_id: str,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_period_chain_effect_probe_start_error_payload(
                    "explicit_sqlite_store_required",
                    "Zwei-Perioden-Ergebnisanzeige erfordert eine explizite "
                    "SQLite-Metadatenquelle",
                    chain_id=chain_id,
                ),
                status_code=400,
            )
        try:
            result = get_strategy_execution_period_chain_effect_probe_result(
                chain_id,
                db_path=Path(str(metadata_source["path"])),
            )
        except StrategyExecutionPeriodChainEffectProbeStartError as exc:
            status_code = 404 if exc.code in {
                "period_chain_not_found",
                "period_chain_store_missing",
            } else 409
            return JSONResponse(
                strategy_execution_period_chain_effect_probe_start_error_payload(
                    exc.code,
                    str(exc),
                    chain_id=exc.chain_id,
                ),
                status_code=status_code,
            )
        return JSONResponse(result.to_dict())

    def strategy_execution_period_chain_effect_probe_history_response(
        chain_id: str,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_period_chain_effect_probe_start_error_payload(
                    "explicit_sqlite_store_required",
                    "Zwei-Perioden-Versuchsverlauf erfordert eine explizite "
                    "SQLite-Metadatenquelle",
                    chain_id=chain_id,
                ),
                status_code=400,
            )
        try:
            result = get_strategy_execution_period_chain_effect_probe_history(
                chain_id,
                db_path=Path(str(metadata_source["path"])),
            )
        except StrategyExecutionPeriodChainEffectProbeStartError as exc:
            status_code = 404 if exc.code in {
                "period_chain_not_found",
                "period_chain_store_missing",
            } else 409
            return JSONResponse(
                strategy_execution_period_chain_effect_probe_start_error_payload(
                    exc.code,
                    str(exc),
                    chain_id=exc.chain_id,
                ),
                status_code=status_code,
            )
        return JSONResponse(result.to_dict())

    async def strategy_execution_candidate_effect_probe_response(
        request: Request,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_candidate_effect_probe_error_payload(
                    "explicit_sqlite_store_required",
                    "Einperioden-Wirkungsprobe erfordert eine explizite SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                strategy_execution_candidate_effect_probe_error_payload(
                    "invalid_json",
                    "Einperioden-Wirkungsprobe ist kein gueltiges JSON",
                ),
                status_code=400,
            )
        try:
            parsed = parse_strategy_execution_candidate_effect_probe_request(
                payload
            )
        except StrategyExecutionCandidateEffectProbeError as exc:
            return JSONResponse(
                strategy_execution_candidate_effect_probe_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=400,
            )
        try:
            result = run_strategy_execution_candidate_effect_probe(
                parsed,
                db_path=Path(str(metadata_source["path"])),
                runner=candidate_effect_probe_runner,
            )
        except StrategyExecutionCandidateEffectProbeError as exc:
            return JSONResponse(
                strategy_execution_candidate_effect_probe_error_payload(
                    exc.code,
                    str(exc),
                    runner_invocation_performed=(
                        exc.runner_invocation_performed
                    ),
                    release_check=exc.release_check,
                ),
                status_code=409,
            )
        if result.execution_performed:
            status_code = 200
        elif any(issue["code"] == "candidate_not_found" for issue in result.release_check.issues):
            status_code = 404
        else:
            status_code = 409
        return JSONResponse(result.to_dict(), status_code=status_code)

    async def strategy_execution_candidate_effect_probe_start_response(
        request: Request,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_candidate_effect_probe_start_error_payload(
                    "explicit_sqlite_store_required",
                    "Workbench-Start erfordert eine explizite SQLite-Metadatenquelle",
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                strategy_execution_candidate_effect_probe_start_error_payload(
                    "invalid_json",
                    "Workbench-Start ist kein gueltiges JSON",
                ),
                status_code=400,
            )
        try:
            parsed = parse_strategy_execution_candidate_effect_probe_request(
                payload
            )
        except StrategyExecutionCandidateEffectProbeError as exc:
            return JSONResponse(
                strategy_execution_candidate_effect_probe_start_error_payload(
                    exc.code,
                    str(exc),
                ),
                status_code=400,
            )
        try:
            result = start_strategy_execution_candidate_effect_probe(
                parsed,
                db_path=Path(str(metadata_source["path"])),
                runner=candidate_effect_probe_runner,
            )
        except StrategyExecutionCandidateEffectProbeStartError as exc:
            status_code = 404 if exc.code == "candidate_not_found" else 409
            return JSONResponse(
                strategy_execution_candidate_effect_probe_start_error_payload(
                    exc.code,
                    str(exc),
                    candidate_id=exc.candidate_id,
                    attempt_id=exc.attempt_id,
                    release_check=exc.release_check,
                    runner_invocation_performed=(
                        exc.runner_invocation_performed
                    ),
                    writes_performed=exc.writes_performed,
                ),
                status_code=status_code,
            )
        return JSONResponse(
            result.to_dict(),
            status_code=200 if result.replayed else 201,
        )

    def strategy_execution_candidate_effect_probe_result_response(
        candidate_id: str,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_candidate_effect_probe_start_error_payload(
                    "explicit_sqlite_store_required",
                    "Ergebnisanzeige erfordert eine explizite SQLite-Metadatenquelle",
                    candidate_id=candidate_id,
                ),
                status_code=400,
            )
        try:
            result = get_strategy_execution_candidate_effect_probe_result(
                candidate_id,
                db_path=Path(str(metadata_source["path"])),
            )
        except StrategyExecutionCandidateEffectProbeStartError as exc:
            status_code = 404 if exc.code == "candidate_not_found" else 409
            return JSONResponse(
                strategy_execution_candidate_effect_probe_start_error_payload(
                    exc.code,
                    str(exc),
                    candidate_id=exc.candidate_id,
                ),
                status_code=status_code,
            )
        return JSONResponse(result.to_dict())

    def strategy_execution_candidate_effect_probe_history_response(
        candidate_id: str,
    ) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get(
            "path"
        ):
            return JSONResponse(
                strategy_execution_candidate_effect_probe_start_error_payload(
                    "explicit_sqlite_store_required",
                    "Versuchsverlauf erfordert eine explizite SQLite-Metadatenquelle",
                    candidate_id=candidate_id,
                ),
                status_code=400,
            )
        try:
            result = get_strategy_execution_candidate_effect_probe_history(
                candidate_id,
                db_path=Path(str(metadata_source["path"])),
            )
        except StrategyExecutionCandidateEffectProbeStartError as exc:
            status_code = 404 if exc.code == "candidate_not_found" else 409
            return JSONResponse(
                strategy_execution_candidate_effect_probe_start_error_payload(
                    exc.code,
                    str(exc),
                    candidate_id=exc.candidate_id,
                ),
                status_code=status_code,
            )
        return JSONResponse(result.to_dict())

    async def strategy_assignment_vu_snapshot_materialization_response(
        request: Request,
    ) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _strategy_assignment_vu_snapshot_materialization_invalid_json_payload(),
                status_code=400,
            )
        return JSONResponse(
            materialize_strategy_assignment_vu_snapshots(payload).to_dict()
        )

    async def strategy_assignment_snapshot_materialization_response(
        request: Request,
    ) -> JSONResponse:
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _strategy_assignment_snapshot_materialization_invalid_json_payload(),
                status_code=400,
            )
        return JSONResponse(
            materialize_strategy_assignment_snapshots(payload).to_dict()
        )

    async def queue_enqueue_response(request: Request) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get("path"):
            return JSONResponse(
                _run_control_queue_error_payload(
                    "run control queue enqueue requires an explicit SQLite metadata source"
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _run_control_queue_error_payload("run control queue enqueue JSON is invalid"),
                status_code=400,
            )
        try:
            dry_run = dry_run_run_control_request(payload, repository)
            if dry_run.issues:
                return JSONResponse(
                    _run_control_queue_error_payload(
                        "run control queue enqueue requires a passing dry-run",
                        list(dry_run.issues),
                    ),
                    status_code=400,
                )
            result = enqueue_run_control_request_object(
                dry_run.request,
                db_path=Path(str(metadata_source["path"])),
            ).to_dict()
        except MetadataImportError as exc:
            return JSONResponse(_run_control_queue_error_payload(str(exc)), status_code=400)
        result["dry_run"] = dry_run.to_dict()
        result["execution_enabled"] = False
        return JSONResponse(result, status_code=201)

    async def execution_release_check_response(request: Request) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get("path"):
            return JSONResponse(
                _run_control_execution_release_error_payload(
                    "run control execution release check requires an explicit SQLite metadata source"
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _run_control_execution_release_error_payload(
                    "run control execution release JSON is invalid"
                ),
                status_code=400,
            )
        try:
            release_request = parse_run_control_execution_release_payload(payload)
            db_path = Path(str(metadata_source["path"]))
            try:
                queue_entry = get_run_control_queue_entry(
                    release_request.queue_id,
                    db_path=db_path,
                ).entry
            except MetadataImportError:
                queue_entry = None
            preflight = preflight_run_control_from_repository(release_request.run_id, repository)
            result = check_run_control_execution_release(
                release_request,
                queue_entry=queue_entry,
                preflight=preflight,
                profiles=build_default_execution_release_profiles(_repo_root()),
                trusted_fixture_root=_repo_root() / "tests" / "fixtures",
            )
        except MetadataImportError as exc:
            return JSONResponse(
                _run_control_execution_release_error_payload(str(exc)),
                status_code=400,
            )
        return JSONResponse(result.to_dict(), status_code=200 if result.release_ready else 409)

    async def adapter_start_response(request: Request) -> JSONResponse:
        if metadata_source.get("storage_kind") != "sqlite" or not metadata_source.get("path"):
            return JSONResponse(
                _run_control_adapter_start_error_payload(
                    "run control adapter start requires an explicit SQLite metadata source"
                ),
                status_code=400,
            )
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse(
                _run_control_adapter_start_error_payload(
                    "run control adapter start JSON is invalid"
                ),
                status_code=400,
            )
        try:
            release_request = parse_run_control_execution_release_payload(payload)
            db_path = Path(str(metadata_source["path"]))
            try:
                queue_entry = get_run_control_queue_entry(
                    release_request.queue_id,
                    db_path=db_path,
                ).entry
            except MetadataImportError:
                queue_entry = None
            release = check_run_control_execution_release(
                release_request,
                queue_entry=queue_entry,
                preflight=preflight_run_control_from_repository(
                    release_request.run_id, repository
                ),
                profiles=build_default_execution_release_profiles(_repo_root()),
                trusted_fixture_root=_repo_root() / "tests" / "fixtures",
            )
            result = start_run_control_adapter(
                release,
                db_path=db_path,
                adapter_runner=effective_adapter_runner,
            )
        except MetadataImportError as exc:
            adapter_started = (
                exc.adapter_started if isinstance(exc, RunControlAdapterStartError) else False
            )
            writes_performed = (
                exc.writes_performed if isinstance(exc, RunControlAdapterStartError) else False
            )
            return JSONResponse(
                _run_control_adapter_start_error_payload(
                    str(exc),
                    adapter_started=adapter_started,
                    writes_performed=writes_performed,
                ),
                status_code=409,
            )
        return JSONResponse(result.to_dict(), status_code=200 if result.replayed else 201)

    if FastAPI is not None:
        app = FastAPI(
            title=APP_NAME,
            version=APP_VERSION,
            description="Lokale Backend-Shell fuer die IMS Workbench.",
        )
        app.mount("/api/ict", create_ict_app())
        app.mount("/api/management-case", create_management_app())
        app.mount("/api/seminar", create_seminar_app())
        app.mount("/api/market", create_market_app())
        app.mount("/api/strategies/guided-period-chain", create_guided_chain_app(metadata_source.get("path") if metadata_source.get("configured") else None))

        @app.get("/api/health")
        def health() -> dict[str, Any]:
            return health_payload()

        @app.get("/api/version")
        def version() -> dict[str, str]:
            return _version_payload()

        @app.get("/api/strategies/catalog")
        def strategies_catalog() -> dict[str, object]:
            return strategy_catalog_payload()

        @app.get("/api/strategies/sector-plan-contract")
        def strategies_sector_plan_contract() -> dict[str, object]:
            return sector_strategy_plan_contract_payload()

        @app.post("/api/strategies/sector-plan-validation", response_model=None)
        async def strategies_sector_plan_validation(request: Request) -> JSONResponse:
            return await sector_strategy_plan_validation_response(request)

        @app.get("/api/model/sector-taxonomy")
        def model_sector_taxonomy() -> dict[str, object]:
            return sector_taxonomy_payload()

        @app.get("/api/model/health-sector-contract")
        def model_health_sector_contract() -> dict[str, object]:
            return health_sector_contract_payload()

        @app.get("/api/model/health-sector-contract/v1")
        def model_health_sector_contract_v1() -> dict[str, object]:
            return health_sector_contract_payload(HEALTH_SECTOR_CONTRACT_V1_VERSION)

        @app.get("/api/model/life-sector-contract")
        def model_life_sector_contract() -> dict[str, object]:
            return life_sector_contract_payload()

        @app.get("/api/model/life-sector-contract/v1")
        def model_life_sector_contract_v1() -> dict[str, object]:
            return life_sector_contract_payload(LIFE_SECTOR_CONTRACT_V1_VERSION)

        @app.get("/api/model/life-sector-contract/v3")
        def model_life_sector_contract_v3() -> dict[str, object]:
            return life_sector_v3_contract_payload()

        @app.get("/api/model/legacy-damage-adapter-contract")
        def model_legacy_damage_adapter_contract() -> dict[str, object]:
            return legacy_damage_adapter_contract_payload()

        @app.get("/api/accounting/model-balance-contract")
        def accounting_model_balance_contract() -> dict[str, object]:
            return model_balance_contract_payload()

        @app.get("/api/accounting/model-balance-contract/v1")
        def accounting_model_balance_contract_v1() -> dict[str, object]:
            return model_balance_contract_payload(MODEL_BALANCE_CONTRACT_V1_VERSION)

        @app.get("/api/accounting/insurer-balance-contract")
        def accounting_insurer_balance_contract() -> dict[str, object]:
            return insurer_balance_workbench_contract_payload()

        @app.post("/api/accounting/insurer-balance", response_model=None)
        async def accounting_insurer_balance(request: Request) -> JSONResponse | Response:
            return await insurer_balance_response(request)

        @app.post("/api/accounting/insurer-balance.xlsx", response_model=None)
        async def accounting_insurer_balance_workbook(request: Request) -> JSONResponse | Response:
            return await insurer_balance_workbook_response(request)

        @app.post("/api/accounting/four-sector-balance", response_model=None)
        async def accounting_four_sector_balance(request: Request) -> JSONResponse:
            return await four_sector_balance_response(request)

        @app.get("/api/accounting/four-sector-balance-contract")
        def accounting_four_sector_balance_contract() -> dict[str, object]:
            return four_sector_balance_contract_payload()

        @app.get("/api/accounting/solvency-model-balance-contract")
        def accounting_solvency_model_balance_contract() -> dict[str, object]:
            return solvency_model_balance_contract_payload()

        @app.post("/api/accounting/solvency-model-balance", response_model=None)
        async def accounting_solvency_model_balance(request: Request) -> JSONResponse:
            return await solvency_model_balance_response(request)

        @app.get("/api/accounting/solvency-scenario-shocks-contract")
        def accounting_solvency_scenario_shocks_contract() -> dict[str, object]:
            return solvency_scenario_shocks_contract_payload()

        @app.post("/api/accounting/solvency-scenario-shocks", response_model=None)
        async def accounting_solvency_scenario_shocks(request: Request) -> JSONResponse:
            return await solvency_scenario_shocks_response(request)

        @app.get("/api/accounting/solvency-risk-modules-contract")
        def accounting_solvency_risk_modules_contract() -> dict[str, object]:
            return solvency_risk_modules_contract_payload()

        @app.post("/api/accounting/solvency-risk-modules", response_model=None)
        async def accounting_solvency_risk_modules(request: Request) -> JSONResponse:
            return await solvency_risk_modules_response(request)

        @app.get("/api/accounting/solvency-risk-aggregation-contract")
        def accounting_solvency_risk_aggregation_contract() -> dict[str, object]:
            return solvency_risk_aggregation_contract_payload()

        @app.post("/api/accounting/solvency-risk-aggregation", response_model=None)
        async def accounting_solvency_risk_aggregation(request: Request) -> JSONResponse:
            return await solvency_risk_aggregation_response(request)

        @app.get("/api/accounting/solvency-capital-readiness-contract")
        def accounting_solvency_capital_readiness_contract() -> dict[str, object]:
            return solvency_capital_readiness_contract_payload()

        @app.post("/api/accounting/solvency-capital-readiness", response_model=None)
        async def accounting_solvency_capital_readiness(request: Request) -> JSONResponse:
            return await solvency_capital_readiness_response(request)

        @app.post("/api/accounting/solvency-capital-readiness.xlsx", response_model=None)
        async def accounting_solvency_capital_readiness_xlsx(request: Request) -> JSONResponse | Response:
            return await solvency_capital_readiness_response(request, workbook=True)

        @app.get("/api/model/solvency-scope-contract")
        def model_solvency_scope_contract() -> dict[str, object]:
            return solvency_scope_contract_payload()

        @app.get("/api/accounting/life-period-chain/contract")
        def accounting_life_period_chain_contract() -> dict[str, object]:
            return life_result_contract_payload()

        @app.get("/api/accounting/life-period-chain/presets")
        def accounting_life_period_chain_presets() -> dict[str, object]:
            return life_workshop_presets_payload()

        @app.post("/api/accounting/life-period-chain/preview", response_model=None)
        async def accounting_life_period_chain_preview(request: Request) -> JSONResponse:
            return await life_preview_response(request)

        @app.post("/api/accounting/life-period-chain/start", response_model=None)
        async def accounting_life_period_chain_start(request: Request) -> JSONResponse:
            return await life_start_response(request)

        @app.get("/api/accounting/life-period-chain/results", response_model=None)
        async def accounting_life_period_chain_results(request: Request) -> JSONResponse:
            return await life_results_response(request)

        @app.get("/api/accounting/life-period-chain/result/{result_id}.xlsx", response_model=None)
        async def accounting_life_period_chain_xlsx(result_id: str, request: Request) -> JSONResponse | Response:
            return await life_result_response(request, result_id, workbook=True)

        @app.get("/api/accounting/life-period-chain/result/{result_id}", response_model=None)
        async def accounting_life_period_chain_result(result_id: str, request: Request) -> JSONResponse | Response:
            return await life_result_response(request, result_id)

        @app.get("/api/accounting/health-period-chain/contract")
        def accounting_health_period_chain_contract() -> dict[str, object]:
            return health_result_contract_payload()

        @app.post("/api/accounting/health-period-chain/preview", response_model=None)
        async def accounting_health_period_chain_preview(request: Request) -> JSONResponse:
            return await health_preview_response(request)

        @app.post("/api/accounting/health-period-chain/start", response_model=None)
        async def accounting_health_period_chain_start(request: Request) -> JSONResponse:
            return await health_start_response(request)

        @app.get("/api/accounting/health-period-chain/results", response_model=None)
        async def accounting_health_period_chain_results(request: Request) -> JSONResponse:
            return await health_results_response(request)

        @app.get("/api/accounting/health-period-chain/result/{result_id}.csv", response_model=None)
        async def accounting_health_period_chain_csv(result_id: str, request: Request) -> JSONResponse | Response:
            return await health_result_response(request, result_id, export="csv")

        @app.get("/api/accounting/health-period-chain/result/{result_id}.json", response_model=None)
        async def accounting_health_period_chain_json(result_id: str, request: Request) -> JSONResponse | Response:
            return await health_result_response(request, result_id, export="json")

        @app.get("/api/accounting/health-period-chain/result/{result_id}.xlsx", response_model=None)
        async def accounting_health_period_chain_xlsx(result_id: str, request: Request) -> JSONResponse | Response:
            return await health_result_response(request, result_id, export="xlsx")

        @app.get("/api/accounting/health-period-chain/result/{result_id}", response_model=None)
        async def accounting_health_period_chain_result(result_id: str, request: Request) -> JSONResponse | Response:
            return await health_result_response(request, result_id)

        @app.get("/api/strategies/assignment-contract")
        def strategies_assignment_contract() -> dict[str, object]:
            return strategy_assignment_contract_payload()

        @app.get("/api/strategies/assignment-draft-contract")
        def strategies_assignment_draft_contract() -> dict[str, object]:
            return strategy_assignment_draft_contract_payload()

        @app.post("/api/strategies/assignment-draft-validation", response_model=None)
        async def strategies_assignment_draft_validation(request: Request) -> JSONResponse:
            return await strategy_assignment_draft_validation_response(request)

        @app.get("/api/strategies/assignment-snapshot-translation-contract")
        def strategies_assignment_snapshot_translation_contract() -> dict[str, object]:
            return strategy_assignment_snapshot_translation_contract_payload()

        @app.post("/api/strategies/assignment-snapshot-translation", response_model=None)
        async def strategies_assignment_snapshot_translation(request: Request) -> JSONResponse:
            return await strategy_assignment_snapshot_translation_response(request)

        @app.get("/api/strategies/assignment-snapshot-context-contract")
        def strategies_assignment_snapshot_context_contract() -> dict[str, object]:
            return strategy_assignment_snapshot_context_contract_payload()

        @app.get("/api/strategies/assignment-snapshot-materialization-contract")
        def strategies_assignment_snapshot_materialization_contract() -> dict[
            str, object
        ]:
            return {
                **strategy_assignment_snapshot_materialization_contract_payload(),
                "operation": (
                    strategy_assignment_snapshot_materialization_operation_contract_payload()
                ),
            }

        @app.get("/api/strategies/assignment-vu-snapshot-materialization-contract")
        def strategies_assignment_vu_snapshot_materialization_contract() -> dict[
            str, object
        ]:
            return _strategy_assignment_vu_snapshot_materialization_contract_payload()

        @app.get("/api/strategies/execution-candidate-contract")
        def strategies_execution_candidate_contract() -> dict[str, object]:
            return strategy_execution_candidate_contract_payload()

        @app.get("/api/strategies/execution-period-chain-contract")
        def strategies_execution_period_chain_contract() -> dict[str, object]:
            return strategy_execution_period_chain_contract_payload()

        @app.get("/api/strategies/execution-period-chain-validation-contract")
        def strategies_execution_period_chain_validation_contract() -> dict[
            str, object
        ]:
            return strategy_execution_period_chain_validation_contract_payload()

        @app.post(
            "/api/strategies/execution-period-chain-validation",
            response_model=None,
        )
        async def strategies_execution_period_chain_validation(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_period_chain_validation_response(request)

        @app.get("/api/strategies/execution-period-chain-resolution-contract")
        def strategies_execution_period_chain_resolution_contract() -> dict[
            str, object
        ]:
            return strategy_execution_period_chain_resolution_contract_payload()

        @app.post(
            "/api/strategies/execution-period-chain-resolution",
            response_model=None,
        )
        async def strategies_execution_period_chain_resolution(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_period_chain_resolution_response(request)

        @app.get("/api/strategies/execution-period-chain-build-contract")
        def strategies_execution_period_chain_build_contract() -> dict[str, object]:
            return strategy_execution_period_chain_build_contract_payload()

        @app.post(
            "/api/strategies/execution-period-chain-build",
            response_model=None,
        )
        async def strategies_execution_period_chain_build(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_period_chain_build_response(request)

        @app.get(
            "/api/strategies/execution-period-chain-five-period-build-contract"
        )
        def strategies_execution_five_period_chain_build_contract() -> dict[
            str, object
        ]:
            return strategy_execution_five_period_chain_build_contract_payload()

        @app.post(
            "/api/strategies/execution-period-chain-five-period-build",
            response_model=None,
        )
        async def strategies_execution_five_period_chain_build(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_five_period_chain_build_response(request)

        @app.get("/api/strategies/execution-period-chain-store-contract")
        def strategies_execution_period_chain_store_contract() -> dict[str, object]:
            return strategy_execution_period_chain_store_contract_payload()

        @app.post(
            "/api/strategies/execution-period-chain-store",
            response_model=None,
        )
        async def strategies_execution_period_chain_store(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_period_chain_store_response(request)

        @app.get(
            "/api/strategies/execution-period-chains",
            response_model=None,
        )
        def strategies_execution_period_chain_overview() -> JSONResponse:
            return strategy_execution_period_chain_overview_response()

        @app.get(
            "/api/strategies/execution-period-chains/{chain_id}",
            response_model=None,
        )
        def strategies_execution_period_chain_read(chain_id: str) -> JSONResponse:
            return strategy_execution_period_chain_read_response(chain_id)

        @app.get("/api/strategies/execution-candidate-validation-contract")
        def strategies_execution_candidate_validation_contract() -> dict[str, object]:
            return strategy_execution_candidate_validation_contract_payload()

        @app.get("/api/strategies/execution-candidate-build-contract")
        def strategies_execution_candidate_build_contract() -> dict[str, object]:
            profile_ids = tuple(
                build_default_strategy_execution_scenario_profiles()
            )
            return strategy_execution_candidate_build_contract_payload(
                known_profile_ids=profile_ids
            )

        @app.get("/api/strategies/execution-candidate-store-contract")
        def strategies_execution_candidate_store_contract() -> dict[str, object]:
            return strategy_execution_candidate_store_contract_payload()

        @app.post(
            "/api/strategies/execution-candidate-validation",
            response_model=None,
        )
        async def strategies_execution_candidate_validation(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_candidate_validation_response(request)

        @app.post(
            "/api/strategies/execution-candidate-build",
            response_model=None,
        )
        async def strategies_execution_candidate_build(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_candidate_build_response(request)

        @app.post(
            "/api/strategies/execution-candidate-store",
            response_model=None,
        )
        async def strategies_execution_candidate_store(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_candidate_store_response(request)

        @app.get(
            "/api/strategies/execution-candidates",
            response_model=None,
        )
        def strategies_execution_candidate_overview() -> JSONResponse:
            return strategy_execution_candidate_overview_response()

        @app.get(
            "/api/strategies/execution-candidates/{candidate_id}",
            response_model=None,
        )
        def strategies_execution_candidate_read(
            candidate_id: str,
        ) -> JSONResponse:
            return strategy_execution_candidate_read_response(candidate_id)

        @app.get(
            "/api/strategies/assignment-vu-snapshot-materialization-validation-contract"
        )
        def strategies_assignment_vu_snapshot_materialization_validation_contract() -> dict[
            str, object
        ]:
            return (
                strategy_assignment_vu_snapshot_materialization_validation_contract_payload()
            )

        @app.post(
            "/api/strategies/assignment-vu-snapshot-materialization-validation",
            response_model=None,
        )
        async def strategies_assignment_vu_snapshot_materialization_validation(
            request: Request,
        ) -> JSONResponse:
            return await strategy_assignment_vu_snapshot_materialization_validation_response(
                request
            )

        @app.get("/api/strategies/assignment-vu-snapshot-state-contract")
        def strategies_assignment_vu_snapshot_state_contract() -> dict[str, object]:
            return strategy_assignment_vu_snapshot_state_contract_payload()

        @app.post(
            "/api/strategies/assignment-vu-snapshot-state-validation",
            response_model=None,
        )
        async def strategies_assignment_vu_snapshot_state_validation(
            request: Request,
        ) -> JSONResponse:
            return await strategy_assignment_vu_snapshot_state_validation_response(
                request
            )

        @app.post(
            "/api/strategies/assignment-vu-snapshot-materialization",
            response_model=None,
        )
        async def strategies_assignment_vu_snapshot_materialization(
            request: Request,
        ) -> JSONResponse:
            return await strategy_assignment_vu_snapshot_materialization_response(
                request
            )

        @app.get(
            "/api/strategies/assignment-snapshot-materialization-validation-contract"
        )
        def strategies_assignment_snapshot_materialization_validation_contract() -> dict[
            str, object
        ]:
            return (
                strategy_assignment_snapshot_materialization_validation_contract_payload()
            )

        @app.post(
            "/api/strategies/assignment-snapshot-context-validation",
            response_model=None,
        )
        async def strategies_assignment_snapshot_context_validation(
            request: Request,
        ) -> JSONResponse:
            return await strategy_assignment_snapshot_context_validation_response(
                request
            )

        @app.post(
            "/api/strategies/assignment-snapshot-materialization-validation",
            response_model=None,
        )
        async def strategies_assignment_snapshot_materialization_validation(
            request: Request,
        ) -> JSONResponse:
            return await (
                strategy_assignment_snapshot_materialization_validation_response(
                    request
                )
            )

        @app.post(
            "/api/strategies/assignment-snapshot-materialization",
            response_model=None,
        )
        async def strategies_assignment_snapshot_materialization(
            request: Request,
        ) -> JSONResponse:
            return await strategy_assignment_snapshot_materialization_response(request)

        @app.get("/api/scenarios")
        def scenarios() -> dict[str, object]:
            return repository.list_scenarios()

        @app.get("/api/scenarios/{scenario_id}", response_model=None)
        def scenario_detail(scenario_id: str) -> dict[str, object] | JSONResponse:
            scenario = repository.get_scenario(scenario_id)
            if scenario is None:
                return JSONResponse(_not_found_payload("scenario", scenario_id), status_code=404)
            return scenario

        @app.get("/api/runs")
        def runs() -> dict[str, object]:
            return repository.list_runs()

        @app.get("/api/runs/{run_id}", response_model=None)
        def run_detail(run_id: str) -> dict[str, object] | JSONResponse:
            run = repository.get_run(run_id)
            if run is None:
                return JSONResponse(_not_found_payload("run", run_id), status_code=404)
            return run

        @app.get("/api/metadata/capabilities")
        def capabilities() -> dict[str, object]:
            return metadata_capabilities()

        @app.get("/api/metadata/source")
        def source() -> dict[str, object]:
            return metadata_source

        @app.get("/api/metadata/consistency")
        def consistency() -> dict[str, object]:
            return consistency_payload()

        @app.get("/api/core-validation/overview")
        def core_validation_overview() -> dict[str, object]:
            return _core_validation_overview_payload()

        @app.get("/api/core-validation/carryover-probe-contract")
        def core_validation_carryover_probe_contract() -> dict[str, object]:
            return core_validation_carryover_probe_api_contract_payload()

        @app.get("/api/run-control/queue")
        def run_control_queue() -> dict[str, object]:
            return queue_overview_payload()

        @app.post("/api/run-control/queue", response_model=None)
        async def run_control_queue_enqueue(request: Request) -> JSONResponse:
            return await queue_enqueue_response(request)

        @app.get("/api/run-control/queue/action-plan")
        def run_control_queue_action_plan(queue_id: str | None = None) -> dict[str, object]:
            return queue_action_plan_payload(queue_id)

        @app.get("/api/run-control/core-diagnostics-bridge")
        def run_control_core_diagnostics_bridge(queue_id: str | None = None) -> dict[str, object]:
            return run_control_core_diagnostics_bridge_payload(queue_id)

        @app.get("/api/run-control/execution-result/{queue_id}", response_model=None)
        def run_control_execution_result(queue_id: str) -> dict[str, object] | JSONResponse:
            return execution_result_response(queue_id)

        @app.get("/api/run-control/execution-history/{queue_id}", response_model=None)
        def run_control_execution_history(queue_id: str) -> dict[str, object] | JSONResponse:
            return execution_history_response(queue_id)

        @app.get("/api/run-control/request-contract")
        def run_control_request_contract() -> dict[str, object]:
            return run_control_request_contract_payload()

        @app.get("/api/run-control/dry-run-contract")
        def run_control_dry_run_contract() -> dict[str, object]:
            return run_control_dry_run_contract_payload()

        @app.get("/api/run-control/adapter-result-contract")
        def run_control_adapter_result_contract() -> dict[str, object]:
            return run_control_adapter_result_api_contract_payload()

        @app.get("/api/run-control/adapter-start-contract")
        def run_control_adapter_start_contract() -> dict[str, object]:
            return run_control_adapter_start_contract_payload()

        @app.get("/api/run-control/strategy-candidate-contract")
        def run_control_strategy_candidate_contract() -> dict[str, object]:
            return strategy_execution_candidate_run_control_contract_payload()

        @app.get("/api/run-control/strategy-period-chain-contract")
        def run_control_strategy_period_chain_contract() -> dict[str, object]:
            return strategy_execution_period_chain_run_control_contract_payload()

        @app.get(
            "/api/run-control/strategy-period-chain-bounded-runner-contract"
        )
        def run_control_strategy_period_chain_bounded_runner_contract() -> dict[
            str, object
        ]:
            return strategy_execution_period_chain_bounded_runner_contract_payload()

        @app.get("/api/run-control/strategy-period-chain-horizon-contract")
        def run_control_strategy_period_chain_horizon_contract() -> dict[str, object]:
            return strategy_execution_period_chain_horizon_contract_payload()

        @app.get(
            "/api/run-control/strategy-period-chain-effect-probe-contract"
        )
        def run_control_strategy_period_chain_effect_probe_contract() -> dict[
            str, object
        ]:
            return strategy_execution_period_chain_effect_probe_contract_payload()

        @app.get(
            "/api/run-control/strategy-period-chain-five-period-effect-probe-contract"
        )
        def run_control_strategy_five_period_effect_probe_contract() -> dict[
            str, object
        ]:
            return strategy_execution_five_period_effect_probe_contract_payload()

        @app.get(
            "/api/run-control/strategy-period-chain-five-period-effect-probe-start-contract"
        )
        def run_control_strategy_five_period_effect_probe_start_contract() -> dict[
            str, object
        ]:
            return strategy_execution_five_period_effect_probe_start_contract_payload()

        @app.get(
            "/api/run-control/strategy-period-chain-effect-probe-start-contract"
        )
        def run_control_strategy_period_chain_effect_probe_start_contract() -> dict[
            str, object
        ]:
            return (
                strategy_execution_period_chain_effect_probe_start_contract_payload()
            )

        @app.get("/api/run-control/strategy-candidate-effect-probe-contract")
        def run_control_strategy_candidate_effect_probe_contract() -> dict[
            str, object
        ]:
            return strategy_execution_candidate_effect_probe_contract_payload()

        @app.post(
            "/api/run-control/strategy-candidate-effect-probe",
            response_model=None,
        )
        async def run_control_strategy_candidate_effect_probe(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_candidate_effect_probe_response(request)

        @app.get(
            "/api/run-control/strategy-candidate-effect-probe-start-contract"
        )
        def run_control_strategy_candidate_effect_probe_start_contract() -> dict[
            str, object
        ]:
            return strategy_execution_candidate_effect_probe_start_contract_payload()

        @app.post(
            "/api/run-control/strategy-candidate-effect-probe-start",
            response_model=None,
        )
        async def run_control_strategy_candidate_effect_probe_start(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_candidate_effect_probe_start_response(
                request
            )

        @app.get(
            "/api/run-control/strategy-candidate-effect-probe-result/{candidate_id}",
            response_model=None,
        )
        def run_control_strategy_candidate_effect_probe_result(
            candidate_id: str,
        ) -> JSONResponse:
            return strategy_execution_candidate_effect_probe_result_response(
                candidate_id
            )

        @app.get(
            "/api/run-control/strategy-candidate-effect-probe-history/{candidate_id}",
            response_model=None,
        )
        def run_control_strategy_candidate_effect_probe_history(
            candidate_id: str,
        ) -> JSONResponse:
            return strategy_execution_candidate_effect_probe_history_response(
                candidate_id
            )

        @app.post(
            "/api/run-control/strategy-candidate-release-check",
            response_model=None,
        )
        async def run_control_strategy_candidate_release_check(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_candidate_run_control_response(request)

        @app.post(
            "/api/run-control/strategy-period-chain-release-check",
            response_model=None,
        )
        async def run_control_strategy_period_chain_release_check(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_period_chain_run_control_response(
                request
            )

        @app.post(
            "/api/run-control/strategy-period-chain-effect-probe",
            response_model=None,
        )
        async def run_control_strategy_period_chain_effect_probe(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_period_chain_effect_probe_response(
                request
            )

        @app.post(
            "/api/run-control/strategy-period-chain-five-period-effect-probe",
            response_model=None,
        )
        async def run_control_strategy_five_period_effect_probe(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_five_period_effect_probe_response(
                request
            )

        @app.post(
            "/api/run-control/strategy-period-chain-extended-effect-probe",
            response_model=None,
        )
        async def run_control_strategy_extended_effect_probe(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_extended_probe_response(request)

        @app.post(
            "/api/run-control/strategy-period-chain-extended-result-bundle",
            response_model=None,
        )
        async def run_control_strategy_extended_result_bundle(
            request: Request,
        ) -> JSONResponse | Response:
            return await strategy_execution_result_bundle_response(request)

        @app.get("/api/run-control/strategy-period-chain-hundred-workbench-contract")
        def run_control_strategy_hundred_workbench_contract() -> dict[str, object]:
            return strategy_execution_hundred_period_workbench_contract()

        @app.post(
            "/api/run-control/strategy-period-chain-five-period-effect-probe-start",
            response_model=None,
        )
        async def run_control_strategy_five_period_effect_probe_start(
            request: Request,
        ) -> JSONResponse:
            return await strategy_execution_five_period_effect_probe_start_response(
                request
            )

        @app.get(
            "/api/run-control/strategy-period-chain-five-period-effect-probe-result/{chain_id}",
            response_model=None,
        )
        def run_control_strategy_five_period_effect_probe_result(
            chain_id: str,
        ) -> JSONResponse:
            return strategy_execution_five_period_effect_probe_result_response(
                chain_id
            )

        @app.get(
            "/api/run-control/strategy-period-chain-five-period-effect-probe-history/{chain_id}",
            response_model=None,
        )
        def run_control_strategy_five_period_effect_probe_history(
            chain_id: str,
        ) -> JSONResponse:
            return strategy_execution_five_period_effect_probe_history_response(
                chain_id
            )

        @app.post(
            "/api/run-control/strategy-period-chain-effect-probe-start",
            response_model=None,
        )
        async def run_control_strategy_period_chain_effect_probe_start(
            request: Request,
        ) -> JSONResponse:
            return await (
                strategy_execution_period_chain_effect_probe_start_response(
                    request
                )
            )

        @app.get(
            "/api/run-control/strategy-period-chain-effect-probe-result/{chain_id}",
            response_model=None,
        )
        def run_control_strategy_period_chain_effect_probe_result(
            chain_id: str,
        ) -> JSONResponse:
            return strategy_execution_period_chain_effect_probe_result_response(
                chain_id
            )

        @app.get(
            "/api/run-control/strategy-period-chain-effect-probe-history/{chain_id}",
            response_model=None,
        )
        def run_control_strategy_period_chain_effect_probe_history(
            chain_id: str,
        ) -> JSONResponse:
            return strategy_execution_period_chain_effect_probe_history_response(
                chain_id
            )

        @app.post("/api/run-control/adapter-release-check", response_model=None)
        async def run_control_adapter_release_check(request: Request) -> JSONResponse:
            return await execution_release_check_response(request)

        @app.post("/api/run-control/adapter-start", response_model=None)
        async def run_control_adapter_start(request: Request) -> JSONResponse:
            return await adapter_start_response(request)

        @app.post("/api/run-control/dry-run", response_model=None)
        async def run_control_dry_run(request: Request) -> JSONResponse:
            return await dry_run_response(request)

        @app.get("/api/run-control/preflight/{run_id}")
        def run_control_preflight(run_id: str) -> dict[str, object]:
            return preflight_payload(run_id)

        @app.get("/api/run-control/queue/{queue_id}", response_model=None)
        def run_control_queue_detail(queue_id: str) -> dict[str, object] | JSONResponse:
            detail = run_control_queue_detail_payload(metadata_source, queue_id)
            if detail is None:
                return JSONResponse(_not_found_payload("run_control_queue", queue_id), status_code=404)
            return detail

        if (dist_dir / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=dist_dir / "assets"), name="assets")

        if (dist_dir / "boardroom").is_dir():
            app.mount("/boardroom", StaticFiles(directory=dist_dir / "boardroom", html=True), name="boardroom")

        @app.get("/", response_model=None)
        def index() -> FileResponse | JSONResponse:
            return index_response()

        return app

    routes: list[Any] = [
        Mount("/api/ict", create_ict_app()),
        Mount("/api/management-case", create_management_app()),
        Mount("/api/seminar", create_seminar_app()),
        Mount("/api/market", create_market_app()),
        Mount("/api/strategies/guided-period-chain", create_guided_chain_app(metadata_source.get("path") if metadata_source.get("configured") else None)),
        Route("/api/health", lambda request: JSONResponse(health_payload())),
        Route("/api/version", lambda request: JSONResponse(_version_payload())),
        Route("/api/strategies/catalog", lambda request: JSONResponse(strategy_catalog_payload())),
        Route(
            "/api/strategies/sector-plan-contract",
            lambda request: JSONResponse(sector_strategy_plan_contract_payload()),
        ),
        Route(
            "/api/strategies/sector-plan-validation",
            sector_strategy_plan_validation_response,
            methods=["POST"],
        ),
        Route(
            "/api/model/sector-taxonomy",
            lambda request: JSONResponse(sector_taxonomy_payload()),
        ),
        Route(
            "/api/model/health-sector-contract",
            lambda request: JSONResponse(health_sector_contract_payload()),
        ),
        Route(
            "/api/model/health-sector-contract/v1",
            lambda request: JSONResponse(
                health_sector_contract_payload(HEALTH_SECTOR_CONTRACT_V1_VERSION)
            ),
        ),
        Route(
            "/api/model/life-sector-contract",
            lambda request: JSONResponse(life_sector_contract_payload()),
        ),
        Route(
            "/api/model/life-sector-contract/v1",
            lambda request: JSONResponse(
                life_sector_contract_payload(LIFE_SECTOR_CONTRACT_V1_VERSION)
            ),
        ),
        Route(
            "/api/model/life-sector-contract/v3",
            lambda request: JSONResponse(life_sector_v3_contract_payload()),
        ),
        Route(
            "/api/model/legacy-damage-adapter-contract",
            lambda request: JSONResponse(legacy_damage_adapter_contract_payload()),
        ),
        Route(
            "/api/accounting/model-balance-contract",
            lambda request: JSONResponse(model_balance_contract_payload()),
        ),
        Route(
            "/api/accounting/model-balance-contract/v1",
            lambda request: JSONResponse(
                model_balance_contract_payload(MODEL_BALANCE_CONTRACT_V1_VERSION)
            ),
        ),
        Route(
            "/api/accounting/insurer-balance-contract",
            lambda request: JSONResponse(insurer_balance_workbench_contract_payload()),
        ),
        Route("/api/accounting/insurer-balance", insurer_balance_response, methods=["POST"]),
        Route("/api/accounting/four-sector-balance", four_sector_balance_response, methods=["POST"]),
        Route(
            "/api/accounting/four-sector-balance-contract",
            lambda request: JSONResponse(four_sector_balance_contract_payload()),
        ),
        Route(
            "/api/accounting/solvency-model-balance-contract",
            lambda request: JSONResponse(solvency_model_balance_contract_payload()),
        ),
        Route(
            "/api/accounting/solvency-model-balance",
            solvency_model_balance_response,
            methods=["POST"],
        ),
        Route(
            "/api/accounting/solvency-scenario-shocks-contract",
            lambda request: JSONResponse(solvency_scenario_shocks_contract_payload()),
        ),
        Route(
            "/api/accounting/solvency-scenario-shocks",
            solvency_scenario_shocks_response,
            methods=["POST"],
        ),
        Route(
            "/api/accounting/solvency-risk-modules-contract",
            lambda request: JSONResponse(solvency_risk_modules_contract_payload()),
        ),
        Route(
            "/api/accounting/solvency-risk-modules",
            solvency_risk_modules_response,
            methods=["POST"],
        ),
        Route(
            "/api/accounting/solvency-risk-aggregation-contract",
            lambda request: JSONResponse(solvency_risk_aggregation_contract_payload()),
        ),
        Route(
            "/api/accounting/solvency-risk-aggregation",
            solvency_risk_aggregation_response,
            methods=["POST"],
        ),
        Route(
            "/api/accounting/solvency-capital-readiness-contract",
            lambda request: JSONResponse(solvency_capital_readiness_contract_payload()),
        ),
        Route(
            "/api/accounting/solvency-capital-readiness",
            solvency_capital_readiness_response,
            methods=["POST"],
        ),
        Route(
            "/api/accounting/solvency-capital-readiness.xlsx",
            solvency_capital_workbook_response,
            methods=["POST"],
        ),
        Route(
            "/api/model/solvency-scope-contract",
            lambda request: JSONResponse(solvency_scope_contract_payload()),
        ),
        Route(
            "/api/accounting/insurer-balance.xlsx",
            insurer_balance_workbook_response,
            methods=["POST"],
        ),
        Route(
            "/api/accounting/life-period-chain/contract",
            lambda request: JSONResponse(life_result_contract_payload()),
        ),
        Route(
            "/api/accounting/life-period-chain/presets",
            lambda request: JSONResponse(life_workshop_presets_payload()),
        ),
        Route(
            "/api/accounting/life-period-chain/preview",
            life_preview_response,
            methods=["POST"],
        ),
        Route(
            "/api/accounting/life-period-chain/start",
            life_start_response,
            methods=["POST"],
        ),
        Route(
            "/api/accounting/life-period-chain/results",
            life_results_response,
        ),
        Route(
            "/api/accounting/life-period-chain/result/{result_id}.xlsx",
            life_result_xlsx_response,
        ),
        Route(
            "/api/accounting/life-period-chain/result/{result_id}",
            life_result_json_response,
        ),
        Route(
            "/api/accounting/health-period-chain/contract",
            lambda request: JSONResponse(health_result_contract_payload()),
        ),
        Route(
            "/api/accounting/health-period-chain/preview",
            health_preview_response,
            methods=["POST"],
        ),
        Route(
            "/api/accounting/health-period-chain/start",
            health_start_response,
            methods=["POST"],
        ),
        Route(
            "/api/accounting/health-period-chain/results",
            health_results_response,
        ),
        Route(
            "/api/accounting/health-period-chain/result/{result_id}.csv",
            health_result_csv_response,
        ),
        Route(
            "/api/accounting/health-period-chain/result/{result_id}.json",
            health_result_export_json_response,
        ),
        Route(
            "/api/accounting/health-period-chain/result/{result_id}.xlsx",
            health_result_xlsx_response,
        ),
        Route(
            "/api/accounting/health-period-chain/result/{result_id}",
            health_result_json_response,
        ),
        Route(
            "/api/strategies/assignment-contract",
            lambda request: JSONResponse(strategy_assignment_contract_payload()),
        ),
        Route(
            "/api/strategies/assignment-draft-contract",
            lambda request: JSONResponse(strategy_assignment_draft_contract_payload()),
        ),
        Route(
            "/api/strategies/assignment-draft-validation",
            strategy_assignment_draft_validation_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/assignment-snapshot-translation-contract",
            lambda request: JSONResponse(
                strategy_assignment_snapshot_translation_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/assignment-snapshot-translation",
            strategy_assignment_snapshot_translation_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/assignment-snapshot-context-contract",
            lambda request: JSONResponse(
                strategy_assignment_snapshot_context_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/assignment-snapshot-materialization-contract",
            lambda request: JSONResponse(
                {
                    **strategy_assignment_snapshot_materialization_contract_payload(),
                    "operation": (
                        strategy_assignment_snapshot_materialization_operation_contract_payload()
                    ),
                }
            ),
        ),
        Route(
            "/api/strategies/assignment-vu-snapshot-materialization-contract",
            lambda request: JSONResponse(
                _strategy_assignment_vu_snapshot_materialization_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/execution-candidate-contract",
            lambda request: JSONResponse(
                strategy_execution_candidate_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/execution-period-chain-contract",
            lambda request: JSONResponse(
                strategy_execution_period_chain_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/execution-period-chain-validation-contract",
            lambda request: JSONResponse(
                strategy_execution_period_chain_validation_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/execution-period-chain-validation",
            strategy_execution_period_chain_validation_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/execution-period-chain-resolution-contract",
            lambda request: JSONResponse(
                strategy_execution_period_chain_resolution_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/execution-period-chain-resolution",
            strategy_execution_period_chain_resolution_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/execution-period-chain-build-contract",
            lambda request: JSONResponse(
                strategy_execution_period_chain_build_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/execution-period-chain-build",
            strategy_execution_period_chain_build_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/execution-period-chain-five-period-build-contract",
            lambda request: JSONResponse(
                strategy_execution_five_period_chain_build_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/execution-period-chain-five-period-build",
            strategy_execution_five_period_chain_build_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/execution-period-chain-store-contract",
            lambda request: JSONResponse(
                strategy_execution_period_chain_store_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/execution-period-chain-store",
            strategy_execution_period_chain_store_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/execution-period-chains",
            lambda request: strategy_execution_period_chain_overview_response(),
        ),
        Route(
            "/api/strategies/execution-period-chains/{chain_id}",
            lambda request: strategy_execution_period_chain_read_response(
                request.path_params["chain_id"]
            ),
        ),
        Route(
            "/api/strategies/execution-candidate-validation-contract",
            lambda request: JSONResponse(
                strategy_execution_candidate_validation_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/execution-candidate-build-contract",
            lambda request: JSONResponse(
                strategy_execution_candidate_build_contract_payload(
                    known_profile_ids=tuple(
                        build_default_strategy_execution_scenario_profiles()
                    )
                )
            ),
        ),
        Route(
            "/api/strategies/execution-candidate-store-contract",
            lambda request: JSONResponse(
                strategy_execution_candidate_store_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/execution-candidate-validation",
            strategy_execution_candidate_validation_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/execution-candidate-build",
            strategy_execution_candidate_build_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/execution-candidate-store",
            strategy_execution_candidate_store_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/execution-candidates",
            lambda request: strategy_execution_candidate_overview_response(),
        ),
        Route(
            "/api/strategies/execution-candidates/{candidate_id}",
            lambda request: strategy_execution_candidate_read_response(
                request.path_params["candidate_id"]
            ),
        ),
        Route(
            "/api/strategies/assignment-vu-snapshot-materialization-validation-contract",
            lambda request: JSONResponse(
                strategy_assignment_vu_snapshot_materialization_validation_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/assignment-vu-snapshot-materialization-validation",
            strategy_assignment_vu_snapshot_materialization_validation_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/assignment-vu-snapshot-state-contract",
            lambda request: JSONResponse(
                strategy_assignment_vu_snapshot_state_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/assignment-vu-snapshot-state-validation",
            strategy_assignment_vu_snapshot_state_validation_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/assignment-vu-snapshot-materialization",
            strategy_assignment_vu_snapshot_materialization_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/assignment-snapshot-materialization-validation-contract",
            lambda request: JSONResponse(
                strategy_assignment_snapshot_materialization_validation_contract_payload()
            ),
        ),
        Route(
            "/api/strategies/assignment-snapshot-context-validation",
            strategy_assignment_snapshot_context_validation_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/assignment-snapshot-materialization-validation",
            strategy_assignment_snapshot_materialization_validation_response,
            methods=["POST"],
        ),
        Route(
            "/api/strategies/assignment-snapshot-materialization",
            strategy_assignment_snapshot_materialization_response,
            methods=["POST"],
        ),
        Route("/api/scenarios", lambda request: JSONResponse(repository.list_scenarios())),
        Route(
            "/api/scenarios/{scenario_id}",
            lambda request: scenario_detail_response(request.path_params["scenario_id"]),
        ),
        Route("/api/runs", lambda request: JSONResponse(repository.list_runs())),
        Route(
            "/api/runs/{run_id}",
            lambda request: run_detail_response(request.path_params["run_id"]),
        ),
        Route("/api/metadata/capabilities", lambda request: JSONResponse(metadata_capabilities())),
        Route("/api/metadata/source", lambda request: JSONResponse(metadata_source)),
        Route("/api/metadata/consistency", lambda request: JSONResponse(consistency_payload())),
        Route("/api/core-validation/overview", lambda request: JSONResponse(_core_validation_overview_payload())),
        Route(
            "/api/core-validation/carryover-probe-contract",
            lambda request: JSONResponse(core_validation_carryover_probe_api_contract_payload()),
        ),
        Route("/api/run-control/queue", lambda request: JSONResponse(queue_overview_payload())),
        Route("/api/run-control/queue", queue_enqueue_response, methods=["POST"]),
        Route("/api/run-control/queue/action-plan", queue_action_plan_response),
        Route("/api/run-control/core-diagnostics-bridge", run_control_core_diagnostics_bridge_response),
        Route(
            "/api/run-control/execution-result/{queue_id}",
            lambda request: execution_result_response(request.path_params["queue_id"]),
        ),
        Route(
            "/api/run-control/execution-history/{queue_id}",
            lambda request: execution_history_response(request.path_params["queue_id"]),
        ),
        Route("/api/run-control/request-contract", lambda request: JSONResponse(run_control_request_contract_payload())),
        Route("/api/run-control/dry-run-contract", lambda request: JSONResponse(run_control_dry_run_contract_payload())),
        Route(
            "/api/run-control/adapter-result-contract",
            lambda request: JSONResponse(run_control_adapter_result_api_contract_payload()),
        ),
        Route(
            "/api/run-control/adapter-start-contract",
            lambda request: JSONResponse(run_control_adapter_start_contract_payload()),
        ),
        Route(
            "/api/run-control/strategy-candidate-contract",
            lambda request: JSONResponse(
                strategy_execution_candidate_run_control_contract_payload()
            ),
        ),
        Route(
            "/api/run-control/strategy-period-chain-contract",
            lambda request: JSONResponse(
                strategy_execution_period_chain_run_control_contract_payload()
            ),
        ),
        Route(
            "/api/run-control/strategy-period-chain-bounded-runner-contract",
            lambda request: JSONResponse(
                strategy_execution_period_chain_bounded_runner_contract_payload()
            ),
        ),
        Route(
            "/api/run-control/strategy-period-chain-horizon-contract",
            lambda request: JSONResponse(
                strategy_execution_period_chain_horizon_contract_payload()
            ),
        ),
        Route(
            "/api/run-control/strategy-period-chain-effect-probe-contract",
            lambda request: JSONResponse(
                strategy_execution_period_chain_effect_probe_contract_payload()
            ),
        ),
        Route(
            "/api/run-control/strategy-period-chain-five-period-effect-probe-contract",
            lambda request: JSONResponse(
                strategy_execution_five_period_effect_probe_contract_payload()
            ),
        ),
        Route(
            "/api/run-control/strategy-period-chain-five-period-effect-probe-start-contract",
            lambda request: JSONResponse(
                strategy_execution_five_period_effect_probe_start_contract_payload()
            ),
        ),
        Route(
            "/api/run-control/strategy-period-chain-effect-probe-start-contract",
            lambda request: JSONResponse(
                strategy_execution_period_chain_effect_probe_start_contract_payload()
            ),
        ),
        Route(
            "/api/run-control/strategy-candidate-effect-probe-contract",
            lambda request: JSONResponse(
                strategy_execution_candidate_effect_probe_contract_payload()
            ),
        ),
        Route(
            "/api/run-control/strategy-candidate-effect-probe",
            strategy_execution_candidate_effect_probe_response,
            methods=["POST"],
        ),
        Route(
            "/api/run-control/strategy-candidate-effect-probe-start-contract",
            lambda request: JSONResponse(
                strategy_execution_candidate_effect_probe_start_contract_payload()
            ),
        ),
        Route(
            "/api/run-control/strategy-candidate-effect-probe-start",
            strategy_execution_candidate_effect_probe_start_response,
            methods=["POST"],
        ),
        Route(
            "/api/run-control/strategy-candidate-effect-probe-result/{candidate_id}",
            lambda request: strategy_execution_candidate_effect_probe_result_response(
                request.path_params["candidate_id"]
            ),
        ),
        Route(
            "/api/run-control/strategy-candidate-effect-probe-history/{candidate_id}",
            lambda request: strategy_execution_candidate_effect_probe_history_response(
                request.path_params["candidate_id"]
            ),
        ),
        Route(
            "/api/run-control/strategy-candidate-release-check",
            strategy_execution_candidate_run_control_response,
            methods=["POST"],
        ),
        Route(
            "/api/run-control/strategy-period-chain-release-check",
            strategy_execution_period_chain_run_control_response,
            methods=["POST"],
        ),
        Route(
            "/api/run-control/strategy-period-chain-effect-probe",
            strategy_execution_period_chain_effect_probe_response,
            methods=["POST"],
        ),
        Route(
            "/api/run-control/strategy-period-chain-five-period-effect-probe",
            strategy_execution_five_period_effect_probe_response,
            methods=["POST"],
        ),
        Route(
            "/api/run-control/strategy-period-chain-extended-effect-probe",
            strategy_execution_extended_probe_response,
            methods=["POST"],
        ),
        Route(
            "/api/run-control/strategy-period-chain-extended-result-bundle",
            strategy_execution_result_bundle_response,
            methods=["POST"],
        ),
        Route(
            "/api/run-control/strategy-period-chain-hundred-workbench-contract",
            lambda request: JSONResponse(strategy_execution_hundred_period_workbench_contract()),
        ),
        Route(
            "/api/run-control/strategy-period-chain-five-period-effect-probe-start",
            strategy_execution_five_period_effect_probe_start_response,
            methods=["POST"],
        ),
        Route(
            "/api/run-control/strategy-period-chain-five-period-effect-probe-result/{chain_id}",
            lambda request: strategy_execution_five_period_effect_probe_result_response(
                request.path_params["chain_id"]
            ),
        ),
        Route(
            "/api/run-control/strategy-period-chain-five-period-effect-probe-history/{chain_id}",
            lambda request: strategy_execution_five_period_effect_probe_history_response(
                request.path_params["chain_id"]
            ),
        ),
        Route(
            "/api/run-control/strategy-period-chain-effect-probe-start",
            strategy_execution_period_chain_effect_probe_start_response,
            methods=["POST"],
        ),
        Route(
            "/api/run-control/strategy-period-chain-effect-probe-result/{chain_id}",
            lambda request: strategy_execution_period_chain_effect_probe_result_response(
                request.path_params["chain_id"]
            ),
        ),
        Route(
            "/api/run-control/strategy-period-chain-effect-probe-history/{chain_id}",
            lambda request: strategy_execution_period_chain_effect_probe_history_response(
                request.path_params["chain_id"]
            ),
        ),
        Route(
            "/api/run-control/adapter-release-check",
            execution_release_check_response,
            methods=["POST"],
        ),
        Route(
            "/api/run-control/adapter-start",
            adapter_start_response,
            methods=["POST"],
        ),
        Route("/api/run-control/dry-run", dry_run_response, methods=["POST"]),
        Route(
            "/api/run-control/preflight/{run_id}",
            lambda request: JSONResponse(preflight_payload(request.path_params["run_id"])),
        ),
        Route(
            "/api/run-control/queue/{queue_id}",
            lambda request: queue_detail_response(request.path_params["queue_id"]),
        ),
        Route("/", lambda request: index_response()),
    ]
    if (dist_dir / "assets").is_dir():
        routes.append(Mount("/assets", StaticFiles(directory=dist_dir / "assets"), name="assets"))
    if (dist_dir / "boardroom").is_dir():
        routes.append(Mount("/boardroom", StaticFiles(directory=dist_dir / "boardroom", html=True), name="boardroom"))
    return Starlette(routes=routes)


app = create_app()
