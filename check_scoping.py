#!/usr/bin/env python3
"""Audit router endpoints for outlet-scoping coverage.

This helper scans app/routers/{auth,inventory,counts,voice}.py and checks that
tenant data handlers enforce get_current_outlet() through a FastAPI dependency.

Run:
    py check_scoping.py
"""

from __future__ import annotations

import ast
import sys
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parent
ROUTER_FILES = [
    ROOT / "app" / "routers" / "auth.py",
    ROOT / "app" / "routers" / "inventory.py",
    ROOT / "app" / "routers" / "counts.py",
    ROOT / "app" / "routers" / "voice.py",
]

# Auth routes intentionally do not depend on get_current_outlet because they
# create/login users before outlet scoping is established.
AUTH_EXEMPT_FUNCTIONS = {"signup", "login"}


@dataclass
class RouteFinding:
    file_path: Path
    function_name: str
    methods: list[str]
    has_scope_dependency: bool
    uses_database: bool
    exempt: bool
    line_number: int


def _is_route_decorator(decorator: ast.expr) -> list[str] | None:
    if not isinstance(decorator, ast.Call):
        return None
    func = decorator.func
    if not isinstance(func, ast.Attribute):
        return None
    if not isinstance(func.value, ast.Name) or func.value.id != "router":
        return None
    if func.attr not in {"get", "post", "put", "patch", "delete", "options", "head"}:
        return None
    return [func.attr.upper()]


def _has_get_current_outlet_dependency(function: ast.FunctionDef) -> bool:
    positional_args = list(function.args.args)
    positional_defaults = list(function.args.defaults)
    positional_default_offset = len(positional_args) - len(positional_defaults)

    for index, _arg in enumerate(positional_args):
        default_index = index - positional_default_offset
        default = positional_defaults[default_index] if default_index >= 0 else None
        if isinstance(default, ast.Call) and isinstance(default.func, ast.Name) and default.func.id == "Depends":
            if default.args and isinstance(default.args[0], ast.Name) and default.args[0].id == "get_current_outlet":
                return True

    for default in function.args.kw_defaults:
        if isinstance(default, ast.Call) and isinstance(default.func, ast.Name) and default.func.id == "Depends":
            if default.args and isinstance(default.args[0], ast.Name) and default.args[0].id == "get_current_outlet":
                return True

    return False


def _uses_database(function: ast.AST) -> bool:
    for node in ast.walk(function):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "get_database":
            return True
    return False


def inspect_file(file_path: Path) -> list[RouteFinding]:
    tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
    findings: list[RouteFinding] = []

    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue

        methods: list[str] = []
        for decorator in node.decorator_list:
            route_methods = _is_route_decorator(decorator)
            if route_methods:
                methods.extend(route_methods)

        if not methods:
            continue

        has_scope_dependency = _has_get_current_outlet_dependency(node)
        uses_database = _uses_database(node)
        exempt = file_path.name == "auth.py" and node.name in AUTH_EXEMPT_FUNCTIONS
        findings.append(
            RouteFinding(
                file_path=file_path,
                function_name=node.name,
                methods=methods,
                has_scope_dependency=has_scope_dependency,
                uses_database=uses_database,
                exempt=exempt,
                line_number=node.lineno,
            )
        )

    return findings


def main() -> int:
    missing: list[RouteFinding] = []
    inspected: list[RouteFinding] = []

    for file_path in ROUTER_FILES:
        if not file_path.exists():
            print(f"[WARN] Missing router file: {file_path}")
            continue
        findings = inspect_file(file_path)
        inspected.extend(findings)
        for finding in findings:
            if finding.exempt:
                print(f"[OK] {file_path.name}:{finding.line_number} {finding.function_name} is auth-exempt.")
                continue
            if not finding.uses_database:
                print(f"[INFO] {file_path.name}:{finding.line_number} {finding.function_name} does not touch the database; scoping not applicable.")
                continue
            if finding.has_scope_dependency:
                print(f"[OK] {file_path.name}:{finding.line_number} {finding.function_name} enforces get_current_outlet().")
                continue
            missing.append(finding)
            print(
                f"[FAIL] {file_path.name}:{finding.line_number} {finding.function_name} {finding.methods} is missing get_current_outlet()."
            )

    if missing:
        print("\nOutlet scoping audit failed.")
        return 1

    print("\nOutlet scoping audit passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())