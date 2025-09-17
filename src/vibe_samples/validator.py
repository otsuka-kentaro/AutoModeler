from __future__ import annotations

"""Utilities for validating sample fixtures."""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from pygltflib import GLTF2

SCHEMA_VERSION_PATTERN = re.compile(r"^0\.9\.[0-9]+$")
STABLE_ID_PATTERN = re.compile(r"^[A-Z0-9_]+$")
NODE_NAME_PATTERN = re.compile(r"^NODE_[A-Z0-9_]+$")
CATEGORY_SET = {
    "floor",
    "wall",
    "ceiling",
    "door",
    "window",
    "opening",
    "furnishing_slot",
    "lighting_slot",
}


@dataclass
class ValidationReport:
    path: Path
    ok: bool
    messages: List[str]

    def extend(self, message: str) -> None:
        self.messages.append(message)
        self.ok = False


class SchemaRegistry:
    """Load and cache JSON Schemas for contract files."""

    def __init__(self, schema_dir: Optional[Path] = None) -> None:
        if schema_dir is None:
            default_dir = Path(__file__).resolve().parents[2] / "docs" / "contracts" / "schemas"
            if not default_dir.exists():
                fallback_dir = Path.cwd() / "docs" / "contracts" / "schemas"
                if fallback_dir.exists():
                    default_dir = fallback_dir
            schema_dir = default_dir
        self.schema_dir = schema_dir
        self._validators: Dict[str, Draft202012Validator] = {}

    def validator_for(self, schema_name: str) -> Draft202012Validator:
        if schema_name in self._validators:
            return self._validators[schema_name]
        schema_path = self.schema_dir / f"{schema_name}.json"
        with schema_path.open("r", encoding="utf-8") as handle:
            schema = json.load(handle)
        self._prepare_schema(schema)
        validator = Draft202012Validator(schema)
        self._validators[schema_name] = validator
        return validator

    def _prepare_schema(self, schema: Dict[str, object]) -> None:
        """Relax known schema limitations for ops definitions."""
        defs = schema.get("$defs")
        if not isinstance(defs, dict):
            return
        op_base = defs.get("operationBase")
        if isinstance(op_base, dict) and op_base.get("additionalProperties") is False:
            # allow command-specific payload fields introduced in allOf clauses
            op_base["additionalProperties"] = True


class SampleValidator:
    """Validate sample directories containing contract fixtures."""

    def __init__(self, schema_dir: Optional[Path] = None) -> None:
        self.registry = SchemaRegistry(schema_dir)

    def validate_sample_dir(self, directory: Path) -> List[ValidationReport]:
        reports: List[ValidationReport] = []
        expected_files = {
            "scene": "scene.json",
            "materials": "materials.ops.json",
            "furniture": "furniture.ops.json",
            "lighting": "lighting.ops.json",
        }
        glb_path = directory / "glb_base.glb"
        json_payloads: Dict[str, Dict[str, object]] = {}

        for key, filename in expected_files.items():
            current_path = directory / filename
            if not current_path.exists():
                report = ValidationReport(current_path, ok=False, messages=["ファイルが見つかりません。"])
                reports.append(report)
                continue
            schema_key = "scene.schema" if key == "scene" else f"{key}.ops.schema"
            report = self._validate_json(current_path, schema_key)
            if report.ok:
                with current_path.open("r", encoding="utf-8") as handle:
                    json_payloads[key] = json.load(handle)
            reports.append(report)

        ingest_ids = self._collect_ingest_ids(json_payloads)
        ingest_report = ValidationReport(directory / "ingest_consistency", True, [])
        if ingest_ids:
            if len(set(ingest_ids.values())) > 1:
                ingest_report.extend(
                    "ingest_id がファイル間で一致していません: "
                    + ", ".join(f"{name}={value}" for name, value in ingest_ids.items())
                )
        reports.append(ingest_report)

        expected_ingest = next(iter(ingest_ids.values()), None)
        glb_report = self._validate_glb(glb_path, expected_ingest)
        reports.append(glb_report)

        return reports

    def _validate_json(self, path: Path, schema_key: str) -> ValidationReport:
        report = ValidationReport(path, True, [])
        try:
            with path.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
        except json.JSONDecodeError as exc:
            report.extend(f"JSON 読み込みに失敗しました: {exc}")
            return report

        try:
            validator = self.registry.validator_for(schema_key)
        except FileNotFoundError:
            report.extend(f"スキーマ {schema_key} が見つかりません。")
            return report

        errors = sorted(validator.iter_errors(payload), key=lambda err: err.path)
        for error in errors:
            location = " / ".join(str(part) for part in error.path) or "<root>"
            report.extend(f"{location}: {error.message}")
        return report

    def _collect_ingest_ids(self, payloads: Dict[str, Dict[str, object]]) -> Dict[str, str]:
        results: Dict[str, str] = {}
        for key, payload in payloads.items():
            ingest_id = payload.get("ingest_id")
            if isinstance(ingest_id, str):
                results[key] = ingest_id
        return results

    def _validate_glb(self, path: Path, expected_ingest: Optional[str]) -> ValidationReport:
        report = ValidationReport(path, True, [])
        if not path.exists():
            report.extend("GLB ファイルが存在しません。")
            return report
        try:
            gltf = GLTF2().load_binary(str(path))
        except Exception as exc:  # pragma: no cover - unexpected path
            report.extend(f"GLB 読み込みに失敗しました: {exc}")
            return report

        if gltf.scene is None or not gltf.scenes:
            report.extend("scenes が定義されていません。")
            return report
        scene = gltf.scenes[gltf.scene]
        if not scene.nodes:
            report.extend("Scene にルートノードがありません。")
            return report

        nodes = gltf.nodes or []
        root_node = nodes[scene.nodes[0]]
        if root_node.name != "Scene_Root":
            report.extend("ルートノード名が Scene_Root ではありません。")
        root_extras = getattr(root_node, "extras", {}) or {}
        contract = root_extras.get("scene_contract")
        if not isinstance(contract, dict):
            report.extend("Scene_Root に scene_contract extras がありません。")
        else:
            if expected_ingest and contract.get("ingest_id") != expected_ingest:
                report.extend(
                    f"Scene_Root の ingest_id ({contract.get('ingest_id')}) が想定({expected_ingest})と一致しません。"
                )

        categories = set()
        for node in nodes:
            extras = getattr(node, "extras", {}) or {}
            contract_data = extras.get("scene_contract")
            if not isinstance(contract_data, dict):
                continue
            if "category" not in contract_data:
                # level やルートなどの管理ノードはスキップ
                continue
            categories.add(contract_data.get("category"))
            self._validate_contract_payload(report, node.name, contract_data)
            if not NODE_NAME_PATTERN.match(node.name):
                report.extend(f"ノード名 {node.name} が命名規則を満たしていません。")

        missing_categories = {"floor", "wall", "ceiling"} - categories
        if missing_categories:
            report.extend("GLB に必須カテゴリが不足しています: " + ", ".join(sorted(missing_categories)))

        return report

    def _validate_contract_payload(self, report: ValidationReport, node_name: str, payload: Dict[str, object]) -> None:
        schema_version = payload.get("schema_version")
        if not isinstance(schema_version, str) or not SCHEMA_VERSION_PATTERN.match(schema_version):
            report.extend(f"{node_name}: schema_version が 0.9.x 形式ではありません。")
        stable_id = payload.get("stable_id")
        if not isinstance(stable_id, str) or not STABLE_ID_PATTERN.match(stable_id):
            report.extend(f"{node_name}: stable_id が命名規則に一致しません。")
        category = payload.get("category")
        if category not in CATEGORY_SET:
            report.extend(f"{node_name}: category '{category}' はサポート対象外です。")
        host_level = payload.get("host_level_id")
        if not isinstance(host_level, str):
            report.extend(f"{node_name}: host_level_id が文字列ではありません。")
        metrics = payload.get("metrics")
        if metrics is not None and not isinstance(metrics, dict):
            report.extend(f"{node_name}: metrics はオブジェクトである必要があります。")


def summarize_reports(reports: Sequence[ValidationReport]) -> Tuple[bool, List[str]]:
    ok = all(report.ok for report in reports)
    messages: List[str] = []
    for report in reports:
        for message in report.messages:
            messages.append(f"{report.path}: {message}")
    return ok, messages

