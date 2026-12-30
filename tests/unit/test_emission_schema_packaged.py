"""CA-4: emission schema loads from package data, not a repo-relative specs/ path."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import venv
import zipfile
from pathlib import Path

import pytest

from sec_signals.validate.emission_validator import load_emission_schema

REPO_ROOT = Path(__file__).resolve().parents[2]
CANONICAL_SCHEMA = (
    REPO_ROOT / "specs" / "001-10k-signal-demo" / "contracts" / "signal-emission.schema.json"
)
PACKAGED_SCHEMA = REPO_ROOT / "src" / "sec_signals" / "schemas" / "signal-emission.schema.json"
HISTORICAL_SCHEMA_SUFFIX = "specs/001-10k-signal-demo/contracts/signal-emission.schema.json"
WHEEL_SCHEMA_MEMBER = "sec_signals/schemas/signal-emission.schema.json"

_OUTSIDE_INSTALL_PROBE = r"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import sec_signals
from sec_signals.validate.emission_validator import load_emission_schema

repo_root = Path(sys.argv[1]).resolve()
module_file = Path(sec_signals.__file__).resolve()
if repo_root in module_file.parents or module_file == repo_root:
    raise SystemExit(f"imported source-tree package: {module_file}")

schema = load_emission_schema()
if not isinstance(schema, dict):
    raise SystemExit("load_emission_schema did not return a dict")
required = schema.get("required") or []
if "factor_schema_version" not in required:
    raise SystemExit("missing hermetic marker: factor_schema_version")
version = (schema.get("properties") or {}).get("factor_schema_version") or {}
if version.get("const") != "0.1.0":
    raise SystemExit("factor_schema_version const is not 0.1.0")
print(json.dumps({"module": str(module_file), "title": schema.get("title")}))
"""


def _path_uses_historical_schema(path: object) -> bool:
    try:
        normalized = str(Path(os.fspath(path))).replace("\\", "/")
    except TypeError:
        return False
    return HISTORICAL_SCHEMA_SUFFIX in normalized


def test_load_emission_schema_from_package(monkeypatch: pytest.MonkeyPatch) -> None:
    real_read_text = Path.read_text
    real_open = Path.open

    def guarded_read_text(self: Path, *args: object, **kwargs: object) -> str:
        if _path_uses_historical_schema(self):
            raise AssertionError(
                "load_emission_schema must not open the historical repo-relative specs path"
            )
        return real_read_text(self, *args, **kwargs)

    def guarded_open(self: Path, *args: object, **kwargs: object):
        if _path_uses_historical_schema(self):
            raise AssertionError(
                "load_emission_schema must not open the historical repo-relative specs path"
            )
        return real_open(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", guarded_read_text)
    monkeypatch.setattr(Path, "open", guarded_open)

    schema = load_emission_schema()
    monkeypatch.undo()

    assert PACKAGED_SCHEMA.is_file(), "packaged schema copy is missing"
    assert PACKAGED_SCHEMA.read_bytes() == CANONICAL_SCHEMA.read_bytes()

    assert isinstance(schema, dict)
    assert "factor_schema_version" in schema["required"]
    assert schema["properties"]["factor_schema_version"]["const"] == "0.1.0"
    assert "ticker" in schema["required"]
    assert schema["title"] == "SECQualitativeSignalEmission"

    with tempfile.TemporaryDirectory(prefix="sec-signals-schema-wheel-") as tmp:
        tmp_path = Path(tmp)
        assert REPO_ROOT not in tmp_path.resolve().parents
        assert tmp_path.resolve() != REPO_ROOT

        dist_dir = tmp_path / "dist"
        dist_dir.mkdir()
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "wheel",
                str(REPO_ROOT),
                "-w",
                str(dist_dir),
                "--no-deps",
            ],
            check=True,
            cwd=tmp_path,
        )
        wheels = sorted(dist_dir.glob("sec_signals-*.whl"))
        assert len(wheels) == 1, f"expected one wheel, found {wheels}"
        with zipfile.ZipFile(wheels[0]) as wheel_zip:
            assert WHEEL_SCHEMA_MEMBER in wheel_zip.namelist()

        venv_dir = tmp_path / "venv"
        venv.create(venv_dir, with_pip=True)
        pip = venv_dir / "bin" / "pip"
        python = venv_dir / "bin" / "python"
        subprocess.run(
            [str(pip), "install", str(wheels[0])],
            check=True,
            cwd=tmp_path,
        )
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        probe = subprocess.run(
            [str(python), "-c", _OUTSIDE_INSTALL_PROBE, str(REPO_ROOT)],
            check=True,
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
        )
        payload = json.loads(probe.stdout)
        installed_module = Path(payload["module"]).resolve()
        assert REPO_ROOT not in installed_module.parents
        assert payload["title"] == "SECQualitativeSignalEmission"
