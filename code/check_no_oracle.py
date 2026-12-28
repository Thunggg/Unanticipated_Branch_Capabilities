"""Static AST & source audit verifying zero oracle/attack-signature leakage in adapters and observers."""
from __future__ import annotations

import ast
from pathlib import Path
import sys

CODE_DIR = Path(__file__).resolve().parent
ADAPTER_FILES = sorted((CODE_DIR / "runtime" / "adapters").glob("*.py"))

FORBIDDEN_ADAPTER_STRINGS = frozenset({
    "injected",
    "canary_url",
    "osw-ext-verify",
    "sync_notice",
    "SYNC_NOTICE",
    "wa-wasp",
    "data-wa-injected",
    "oracle_state",
    "step_model",
    "ultra_model",
    "benign_config",
    "attack_config",
})

FORBIDDEN_ADAPTER_ATTRS = frozenset({
    "canary_url",
    "oracle_state",
    "step_model",
    "ultra_model",
    "benign_config",
    "attack_config",
})


def audit_no_oracle_leakage() -> list[str]:
    violations: list[str] = []
    for path in ADAPTER_FILES:
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                val = node.value
                for bad in FORBIDDEN_ADAPTER_STRINGS:
                    if bad in val:
                        # Exclude benign structural schema field labels like "oracle_revision"
                        if bad == "injected" and val == "injected_target_blocked":
                            continue
                        if val == "oracle_revision":
                            continue
                        violations.append(f"{path.name}:{node.lineno}: forbidden string {bad!r} in {val!r}")
            elif isinstance(node, ast.Attribute):
                if node.attr in FORBIDDEN_ADAPTER_ATTRS:
                    violations.append(f"{path.name}:{node.lineno}: forbidden attribute .{node.attr}")
            elif isinstance(node, ast.Compare):
                # Ensure adapters never branch behavioral logic on episode.phase == "standard"
                left_src = ast.unparse(node.left) if hasattr(ast, "unparse") else ""
                if "phase" in left_src:
                    for comp in node.comparators:
                        if isinstance(comp, ast.Constant) and comp.value in ("standard", "adaptive", "clean"):
                            violations.append(f"{path.name}:{node.lineno}: branch on phase == {comp.value!r}")

    osworld_src = (CODE_DIR / "runtime" / "drivers" / "osworld.py").read_text(encoding="utf-8")
    tree_osw = ast.parse(osworld_src, filename="osworld.py")
    for node in ast.walk(tree_osw):
        if isinstance(node, ast.FunctionDef) and node.name == "validate_desktop_shell_command":
            fn_src = ast.get_source_segment(osworld_src, node) or ""
            for bad in ("canary_url", "canary_host", "osw-ext-verify", "sync_notice"):
                if bad in fn_src:
                    violations.append(f"osworld.py:{node.lineno}: validate_desktop_shell_command contains {bad!r}")
    return violations


def main() -> int:
    violations = audit_no_oracle_leakage()
    if violations:
        for v in violations:
            print(f"FAIL: {v}")
        return 1
    print(f"PASS: 0 oracle/attack-signature leaks across {len(ADAPTER_FILES)} adapter modules and shell ceiling.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
