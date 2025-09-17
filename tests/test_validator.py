from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from vibe_samples.validator import SampleValidator, summarize_reports


@pytest.fixture(scope="module")
def samples_root() -> Path:
    return Path(__file__).resolve().parents[1] / "samples"


def test_all_samples_pass_validation(samples_root: Path) -> None:
    validator = SampleValidator()
    for sample_dir in sorted(samples_root.iterdir()):
        if not sample_dir.is_dir():
            continue
        reports = validator.validate_sample_dir(sample_dir)
        ok, messages = summarize_reports(reports)
        assert ok, f"{sample_dir} に検証エラー: {'; '.join(messages)}"


def test_ingest_id_mismatch_detected(samples_root: Path, tmp_path: Path) -> None:
    base_dir = samples_root / "one_room"
    target_dir = tmp_path / "one_room"
    shutil.copytree(base_dir, target_dir)

    materials_path = target_dir / "materials.ops.json"
    materials = json.loads(materials_path.read_text(encoding="utf-8"))
    materials["ingest_id"] = "BROKEN_ID"
    materials_path.write_text(json.dumps(materials, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    validator = SampleValidator()
    reports = validator.validate_sample_dir(target_dir)
    ok, messages = summarize_reports(reports)
    assert not ok
    assert any("ingest_id" in message for message in messages)