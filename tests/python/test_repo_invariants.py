"""Mechanically enforce repo conventions that have previously decayed silently:
the flat-script ban (2026-06-12), the no-tracked-artifacts rule, the
no-tracked-root-binaries rule, the test-shim ban, and the regulatory-watch
review dates. See plans/2026-07-22-ci-truth-correctness-sprint-plan.md
PHASE-02/PHASE-03 and plans/2026-08-06-ci-gate-integrity-and-second-orchestrator-plan.md
PHASE-02.
"""

from __future__ import annotations

import ast
import importlib
import importlib.util
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

ROOT_BINARY_SUFFIXES = {".png", ".pptx", ".xlsx", ".xlsm"}


def _tracked_files(prefix: str = "") -> list[str]:
    command = ["git", "ls-files"]
    if prefix:
        command += ["--", prefix]
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in completed.stdout.splitlines() if line]


def test_no_flat_python_scripts():
    flat_scripts = [
        path
        for path in _tracked_files("scripts/python")
        if path.count("/") == 2 and path.endswith(".py") and Path(path).name != "__init__.py"
    ]
    assert flat_scripts == [], (
        "scripts must live under scripts/python/{reopt,pysam,integration}/, "
        f"not the flat scripts/python/ level: {flat_scripts}"
    )


def test_no_test_shims():
    """A .py file directly under tests/ that just delegates to another file is
    the same shape of shim the flat scripts/python/*.py ban removed (2026-06-12);
    tests/cross_validate.py was deleted for it on 2026-08-06."""
    shims = [
        path
        for path in _tracked_files("tests")
        if path.count("/") == 1 and path.endswith(".py") and Path(path).name not in {"__init__.py", "conftest.py"}
    ]
    assert shims == [], f"test shims must not live flat under tests/: {shims}"


def test_no_tracked_artifacts():
    tracked = _tracked_files("artifacts")
    assert tracked == [], f"artifacts/ is git-ignored by design; found tracked files: {tracked}"


def test_no_root_level_binaries():
    root_binaries = [
        path
        for path in _tracked_files()
        if "/" not in path and Path(path).suffix in ROOT_BINARY_SUFFIXES
    ]
    assert root_binaries == [], f"tracked root-level binaries found: {root_binaries}"


def test_regression_fixtures_are_small():
    """Gzipped regression fixtures must stay under 2 MB each and 5 MB total."""
    fixtures = [
        REPO_ROOT / "tests" / "fixtures" / "regression" / "ninhsim_case2_settlement.json.gz",
        REPO_ROOT / "tests" / "fixtures" / "regression" / "saigon18_scenario_d.json.gz",
    ]
    total = 0
    for path in fixtures:
        assert path.exists(), f"fixture missing: {path}"
        size = path.stat().st_size
        assert size < 2_000_000, f"{path.name} is {size} bytes, exceeds 2 MB"
        total += size
    assert total < 5_000_000, f"total fixture size {total} exceeds 5 MB"
    factory = REPO_ROOT / "tests" / "fixtures" / "factory_a"
    assert factory.is_dir()
    total_factory = sum(p.stat().st_size for p in factory.glob("*.json"))
    assert total_factory < 5_000_000, f"factory_a fixtures too large: {total_factory}"


def test_regulatory_watch_table_is_readable():
    """Every policy row needs a valid review date. The dates themselves are checked by the
    review-dates CI job, so a passed date does not fail the suite for unrelated work."""
    script = REPO_ROOT / "scripts" / "python" / "reopt" / "check_review_dates.py"
    result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout + result.stderr


def test_no_python_file_is_over_a_thousand_lines():
    """Split a file that nears the cap by responsibility."""
    too_long = {
        path: count
        for folder in ("src", "scripts", "tests")
        for path in _tracked_files(folder)
        if path.endswith(".py")
        and (count := len((REPO_ROOT / path).read_text(encoding="utf-8").splitlines())) > 1000
    }
    assert not too_long


def test_scripts_import_only_names_the_package_has():
    """Most scripts run by hand, so no other test notices when a helper they import is removed."""
    missing = []
    for path in _tracked_files("scripts/python"):
        if not path.endswith(".py"):
            continue
        for node in ast.walk(ast.parse((REPO_ROOT / path).read_text(encoding="utf-8"))):
            if not isinstance(node, ast.ImportFrom) or not (node.module or "").startswith("reopt_pysam_vn"):
                continue
            module = importlib.import_module(node.module)
            for alias in node.names:
                is_package = hasattr(module, "__path__")
                if not hasattr(module, alias.name) and not (
                    is_package and importlib.util.find_spec(f"{node.module}.{alias.name}")
                ):
                    missing.append(f"{path}:{node.lineno} {node.module}.{alias.name}")
    assert not missing


NUMBER_FALLBACK_CAP = 101  # Lowered from 110 in Batch 2a (live integration modules). Lower only; never raise.


def _trees(*folders: str) -> dict[str, ast.Module]:
    return {
        path: ast.parse((REPO_ROOT / path).read_text(encoding="utf-8"))
        for folder in folders
        for path in _tracked_files(folder)
        if path.endswith(".py")
    }


def _has_number(node: ast.AST) -> bool:
    return any(isinstance(n, ast.Constant) and type(n.value) in (int, float) for n in ast.walk(node))


def _is_get(node: ast.AST) -> bool:
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get"


def test_no_new_number_stands_in_for_a_missing_value():
    """`.get(key, 4800.0)` and `except: return 2000.0` hide a wrong key or a failed load: Case 3 once
    reported an EVN price of 0, and procurement a flat 2,000 VND/kWh (87f1135, 8863b32).
    Read the key directly, or let the error through."""
    found = []
    for path, tree in _trees("src/python/reopt_pysam_vn/integration", "scripts/python/integration").items():
        for node in ast.walk(tree):
            if _is_get(node) and len(node.args) == 2 and _has_number(node.args[1]):
                found.append(f"{path}:{node.lineno}")
            elif isinstance(node, ast.ExceptHandler):
                returns = [n for n in ast.walk(node) if isinstance(n, ast.Return) and n.value]
                found += [f"{path}:{n.lineno}" for n in returns if _has_number(n.value)]
    assert len(found) == NUMBER_FALLBACK_CAP, (
        f"{len(found)} number fallbacks, cap {NUMBER_FALLBACK_CAP}. Over: remove the new one. Under: lower the cap."
    )


def test_pysam_outputs_are_read_by_names_that_exist():
    """A misspelt output name reads as None, so Case 3's developer NPV and IRR were always empty (a5030b8)."""
    written = {
        n.value
        for tree in _trees("src/python/reopt_pysam_vn/pysam").values()
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    }
    unknown = []
    for path, tree in _trees("src/python/reopt_pysam_vn/integration", "scripts/python/integration").items():
        for node in ast.walk(tree):
            if not (_is_get(node) and node.args and isinstance(node.args[0], ast.Constant)):
                continue
            source = node.func.value
            from_outputs = (isinstance(source, ast.Name) and source.id == "outputs") or (
                _is_get(source) and isinstance(source.args[0], ast.Constant) and source.args[0].value == "outputs"
            )
            if from_outputs and node.args[0].value not in written:
                unknown.append(f"{path}:{node.lineno} {node.args[0].value}")
    assert not unknown


# General engine modules under src/python/reopt_pysam_vn/integration/.
# Any other .py module in that package is a per-deal case module.
GENERAL_INTEGRATION_MODULES = frozenset({
    "__init__",
    "assumptions",
    "bridge",
    "dppa_settlement_design",
    "market_reference",
    "matching",
    "procurement",
    "project_catalog",
    "settlement",
    "strike_search",
})
CASE_MODULE_CAP = 9  # 2027-01-02 count. Lower it when a case module is retired; never raise it.
CASE_MODULE_SCRIPT_IMPORT_CAP = 23  # 2027-01-02 count (down from 25 after Case 3 moved onto analysis).


def _case_module_names() -> set[str]:
    return {
        Path(path).stem
        for path in _tracked_files("src/python/reopt_pysam_vn/integration")
        if path.endswith(".py") and Path(path).stem not in GENERAL_INTEGRATION_MODULES
    }


def _scripts_importing_case_modules(case_modules: set[str]) -> list[str]:
    importing = []
    for path, tree in _trees("scripts/python").items():
        found = False
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                parts = node.module.split(".")
                if any(mod in parts for mod in case_modules):
                    found = True
                    break
                if node.module == "reopt_pysam_vn.integration" and any(
                    alias.name in case_modules for alias in node.names
                ):
                    found = True
                    break
            elif isinstance(node, ast.Import):
                if any(mod in alias.name.split(".") for alias in node.names for mod in case_modules):
                    found = True
                    break
        if found:
            importing.append(path)
    return sorted(importing)


def test_case_module_count_cannot_grow():
    """A new deal extends the general path instead of adding a one-off case module."""
    case_modules = sorted(_case_module_names())
    assert len(case_modules) == CASE_MODULE_CAP, (
        f"{len(case_modules)} case modules ({case_modules}), cap {CASE_MODULE_CAP}. "
        "Over: express the deal on reopt_pysam_vn.analysis. Under: lower the cap."
    )


def test_scripts_importing_case_modules_cannot_grow():
    """Scripts should call reopt_pysam_vn.analysis rather than importing per-deal case modules."""
    case_modules = _case_module_names()
    importing = _scripts_importing_case_modules(case_modules)
    assert len(importing) == CASE_MODULE_SCRIPT_IMPORT_CAP, (
        f"{len(importing)} scripts import case modules, cap {CASE_MODULE_SCRIPT_IMPORT_CAP}. "
        f"Over: route through reopt_pysam_vn.analysis. Under: lower the cap. Scripts: {importing}"
    )
