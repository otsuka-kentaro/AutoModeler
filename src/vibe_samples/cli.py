from __future__ import annotations

"""Command line interface for sample validation."""

import argparse
import sys
from pathlib import Path

from .validator import SampleValidator, summarize_reports


def _collect_sample_dirs(base_path: Path) -> list[Path]:
    if (base_path / "scene.json").exists():
        return [base_path]
    if not base_path.is_dir():
        return []
    return sorted(
        [candidate for candidate in base_path.iterdir() if candidate.is_dir() and (candidate / "scene.json").exists()]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="docs/contracts のスキーマに基づきサンプルを検証します。")
    parser.add_argument("path", nargs="?", default="samples", help="検証対象のディレクトリ (既定: samples)")
    parser.add_argument("--schema-dir", type=Path, help="スキーマ JSON が格納されたディレクトリを指定します。")
    parser.add_argument("--fail-fast", action="store_true", help="最初の失敗で処理を停止します。")
    args = parser.parse_args(argv)

    base_path = Path(args.path).resolve()
    if not base_path.exists():
        print(f"指定パスが見つかりません: {base_path}", file=sys.stderr)
        return 1

    sample_dirs = _collect_sample_dirs(base_path)
    if not sample_dirs:
        print(f"サンプルディレクトリが見つかりません: {base_path}", file=sys.stderr)
        return 1

    validator = SampleValidator(args.schema_dir)
    overall_ok = True

    for directory in sample_dirs:
        reports = validator.validate_sample_dir(directory)
        ok, messages = summarize_reports(reports)
        if ok:
            print(f"[OK] {directory}")
        else:
            overall_ok = False
            print(f"[NG] {directory}")
            for message in messages:
                print(f"  - {message}")
            if args.fail_fast:
                break

    return 0 if overall_ok else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())