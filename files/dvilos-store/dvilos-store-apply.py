#!/usr/bin/env python3
"""Privileged helper for dvilOS Store.

Safely updates selectedApps and extraPackages in /etc/dvilos/local.nix,
validates Nix syntax, and runs nixos-rebuild switch. Restores the previous
local.nix automatically if the rebuild fails.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ATTR_RE = re.compile(r"^[A-Za-z0-9_+'-]+(\.[A-Za-z0-9_+'-]+)*$")
CANONICAL_ORDER = [
    "hostname",
    "username",
    "fullName",
    "authorizedKeys",
    "timezone",
    "locale",
    "keymap",
    "includeApps",
    "selectedApps",
    "extraPackages",
]


def run_nix_json(expr: str) -> Any:
    proc = subprocess.run(
        ["nix-instantiate", "--eval", "--strict", "--json", "--expr", expr],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Error al evaluar Nix: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def load_catalog_module_ids(catalog_nix: Path) -> list[str]:
    if not catalog_nix.exists():
        return []
    expr = (
        f"let c = import {catalog_nix}; "
        "in builtins.concatMap (cat: map (a: a.id) cat.apps) c"
    )
    ids = run_nix_json(expr)
    return [str(x) for x in ids]


def nix_escape_str(s: str) -> str:
    escaped = (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("${", "\\${")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def nix_key(k: str) -> str:
    if re.match(r"^[A-Za-z_][A-Za-z0-9_'-]*$", k):
        return k
    return nix_escape_str(k)


def format_nix(val: Any, indent: int = 0) -> str:
    pad = " " * indent
    next_pad = " " * (indent + 2)
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    if isinstance(val, str):
        return nix_escape_str(val)
    if isinstance(val, list):
        if not val:
            return "[ ]"
        items = "\n".join(f"{next_pad}{format_nix(item, indent + 2)}" for item in val)
        return f"[\n{items}\n{pad}]"
    if isinstance(val, dict):
        if not val:
            return "{ }"
        lines = []
        keys = [k for k in CANONICAL_ORDER if k in val] + [
            k for k in val.keys() if k not in CANONICAL_ORDER
        ]
        for k in keys:
            lines.append(f"{next_pad}{nix_key(k)} = {format_nix(val[k], indent + 2)};")
        body = "\n".join(lines)
        return f"{{\n{body}\n{pad}}}"
    raise TypeError(f"Tipo Nix no soportado: {type(val).__name__}")


def dedupe_preserve(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def compute_updated_local(
    current: dict[str, Any],
    all_module_ids: list[str],
    plan: dict[str, Any],
) -> dict[str, Any]:
    add_modules = [str(x) for x in plan.get("addModules", [])]
    remove_modules = set(str(x) for x in plan.get("removeModules", []))
    add_packages = [str(x) for x in plan.get("addPackages", [])]
    remove_packages = set(str(x) for x in plan.get("removePackages", []))

    valid_modules = set(all_module_ids)
    for m in add_modules:
        if valid_modules and m not in valid_modules:
            raise ValueError(f"Módulo desconocido en el catálogo: {m}")
    for p in add_packages:
        if not ATTR_RE.match(p):
            raise ValueError(f"Nombre de paquete Nixpkgs no válido: {p}")

    # Materialize current effective selectedApps if it was omitted
    if "selectedApps" in current and isinstance(current["selectedApps"], list):
        effective_modules = [str(x) for x in current["selectedApps"]]
    else:
        include_apps = current.get("includeApps", True)
        effective_modules = list(all_module_ids) if include_apps else []

    new_modules = [m for m in effective_modules if m not in remove_modules]
    for m in add_modules:
        if m not in new_modules:
            new_modules.append(m)
    new_modules = dedupe_preserve(new_modules)

    current_extra = current.get("extraPackages", [])
    if not isinstance(current_extra, list):
        current_extra = []
    new_extra = [str(p) for p in current_extra if str(p) not in remove_packages]
    for p in add_packages:
        if p not in new_extra:
            new_extra.append(p)
    new_extra = dedupe_preserve(new_extra)

    updated = dict(current)
    updated["includeApps"] = len(new_modules) > 0
    updated["selectedApps"] = new_modules
    updated["extraPackages"] = new_extra
    return updated


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply dvilOS Store package changes.")
    parser.add_argument("plan", help="Path to JSON plan file")
    parser.add_argument(
        "--local-nix",
        default="/etc/dvilos/local.nix",
        help="Path to local.nix (default: /etc/dvilos/local.nix)",
    )
    parser.add_argument(
        "--catalog-nix",
        default="/etc/nixos/modules/apps-catalog.nix",
        help="Path to apps-catalog.nix",
    )
    parser.add_argument(
        "--flake",
        default="/etc/nixos#dvilOS",
        help="Flake target for nixos-rebuild",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Update local.nix and validate syntax without running nixos-rebuild",
    )
    args = parser.parse_args()

    local_path = Path(args.local_nix)
    catalog_path = Path(args.catalog_nix)
    plan_path = Path(args.plan)

    if not local_path.exists():
        print(f"Error: no existe {local_path}. ¿Estás en modo Live?", file=sys.stderr, flush=True)
        return 1
    if not plan_path.exists():
        print(f"Error: no se encontró el archivo de cambios {plan_path}.", file=sys.stderr, flush=True)
        return 1

    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        current = run_nix_json(f"import {local_path}")
        if not isinstance(current, dict):
            raise ValueError("local.nix debe devolver un conjunto de atributos Nix.")
        all_module_ids = load_catalog_module_ids(catalog_path)
        updated = compute_updated_local(current, all_module_ids, plan)
        rendered = format_nix(updated) + "\n"
    except Exception as exc:
        print(f"Error preparando la configuración: {exc}", file=sys.stderr, flush=True)
        return 1

    tmp_fd, tmp_name = tempfile.mkstemp(prefix=".local.nix.", dir=str(local_path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as fh:
            fh.write(rendered)
        os.chmod(tmp_path, 0o644)

        parse = subprocess.run(
            ["nix-instantiate", "--parse", str(tmp_path)],
            capture_output=True,
            text=True,
        )
        if parse.returncode != 0:
            print(f"Error de sintaxis en el nuevo local.nix: {parse.stderr.strip()}", file=sys.stderr, flush=True)
            tmp_path.unlink(missing_ok=True)
            return 1
    except Exception as exc:
        tmp_path.unlink(missing_ok=True)
        print(f"Error escribiendo local.nix temporal: {exc}", file=sys.stderr, flush=True)
        return 1

    backup_path = local_path.with_suffix(".nix.bak")
    shutil.copy2(local_path, backup_path)
    os.replace(tmp_path, local_path)
    print(f"Configuración actualizada en {local_path}.", flush=True)

    if args.dry_run:
        backup_path.unlink(missing_ok=True)
        print("Modo --dry-run: sintaxis validada correctamente sin reconstruir el sistema.", flush=True)
        return 0

    print(f"Ejecutando nixos-rebuild switch --impure --flake {args.flake}...", flush=True)
    proc = subprocess.Popen(
        ["nixos-rebuild", "switch", "--impure", "--flake", args.flake],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        print(line, end="", flush=True)
    rc = proc.wait()

    if rc != 0:
        print(
            "\nError al aplicar los cambios. Restaurando /etc/dvilos/local.nix anterior...",
            file=sys.stderr,
            flush=True,
        )
        shutil.copy2(backup_path, local_path)
        backup_path.unlink(missing_ok=True)
        print("Se ha restaurado /etc/dvilos/local.nix correctamente.", file=sys.stderr, flush=True)
        return rc

    backup_path.unlink(missing_ok=True)
    print("\n¡Cambios aplicados correctamente!", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
