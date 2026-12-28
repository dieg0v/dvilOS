#!/usr/bin/env python3
"""Privileged helper for dvilOS Store.

Safely updates selectedApps/extraPackages in /etc/dvilos/local.nix and
machine-local nixpkgs pins/holds/history in /etc/dvilos/apps-pins.json,
validates syntax, and runs nixos-rebuild switch. Restores previous files
automatically if the rebuild fails, and supports auto-hold on failure when
updating applications.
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

from dvilos_store_pins import (
    PINS_PATH,
    is_valid_pin,
    load_apps_pins,
    now_iso,
    record_history_entry,
    test_build_app_at_pin,
    validate_pins_data,
)

UI_TRANSLATIONS: dict[str, dict[str, str]] = {
    "Unsupported Nix type: {detail}": {"en": "Unsupported Nix type: {detail}", "es": "Tipo Nix no soportado: {detail}"},
    "Configuration updated in {local_path}.": {"en": "Configuration updated in {local_path}.", "es": "Configuración actualizada en {local_path}."},
    "Pins updated in {pins_path}.": {"en": "Pins updated in {pins_path}.", "es": "Versiones actualizadas en {pins_path}."},
    "Running nixos-rebuild switch --impure --flake {flake}...": {"en": "Running nixos-rebuild switch --impure --flake {flake}...", "es": "Ejecutando nixos-rebuild switch --impure --flake {flake}..."},
    "\nChanges applied successfully!": {"en": "\nChanges applied successfully!", "es": "\n¡Cambios aplicados correctamente!"},
    "Error evaluating Nix: {detail}": {"en": "Error evaluating Nix: {detail}", "es": "Error al evaluar Nix: {detail}"},
    "Error: {local_path} does not exist. Are you in Live Mode?": {"en": "Error: {local_path} does not exist. Are you in Live Mode?", "es": "Error: no existe {local_path}. ¿Estás en modo Live?"},
    "Error: changes file {plan_path} not found.": {"en": "Error: changes file {plan_path} not found.", "es": "Error: no se encontró el archivo de cambios {plan_path}."},
    "--dry-run mode: syntax validated successfully without rebuilding the system.": {"en": "--dry-run mode: syntax validated successfully without rebuilding the system.", "es": "Modo --dry-run: sintaxis validada correctamente sin reconstruir el sistema."},
    "\nError applying changes. Restoring previous configuration...": {"en": "\nError applying changes. Restoring previous configuration...", "es": "\nError al aplicar los cambios. Restaurando la configuración anterior..."},
    "Previous configuration was restored successfully.": {"en": "Previous configuration was restored successfully.", "es": "La configuración anterior se ha restaurado correctamente."},
    "Unknown catalog module: {m}": {"en": "Unknown catalog module: {m}", "es": "Módulo desconocido en el catálogo: {m}"},
    "Invalid Nixpkgs package name: {p}": {"en": "Invalid Nixpkgs package name: {p}", "es": "Nombre de paquete Nixpkgs no válido: {p}"},
    "local.nix must return a Nix attribute set.": {"en": "local.nix must return a Nix attribute set.", "es": "local.nix debe devolver un conjunto de atributos Nix."},
    "Error preparing configuration: {exc}": {"en": "Error preparing configuration: {exc}", "es": "Error preparando la configuración: {exc}"},
    "Syntax error in the new local.nix: {detail}": {"en": "Syntax error in the new local.nix: {detail}", "es": "Error de sintaxis en el nuevo local.nix: {detail}"},
    "Error writing temporary configuration: {exc}": {"en": "Error writing temporary configuration: {exc}", "es": "Error escribiendo la configuración temporal: {exc}"},
    "\nUpdate failed. Checking which application caused the error...": {"en": "\nUpdate failed. Checking which application caused the error...", "es": "\nLa actualización falló. Comprobando qué aplicación provocó el error..."},
    "Holding {name} at its current version ({version}) and retrying update...": {"en": "Holding {name} at its current version ({version}) and retrying update...", "es": "Reteniendo {name} en su versión actual ({version}) y reintentando la actualización..."},
    "Could not isolate a single failing application.": {"en": "Could not isolate a single failing application.", "es": "No se pudo aislar ninguna aplicación concreta con error."},
    "\nUpdate applied with held applications.": {"en": "\nUpdate applied with held applications.", "es": "\nActualización aplicada con aplicaciones retenidas."},
}
_locale_override: str | None = None

NETWORK_ERROR_RE = re.compile(
    r"could not resolve host|temporary failure in name resolution|name or service not known|"
    r"network is unreachable|no route to host|unable to download|failed to connect|"
    r"connection timed out|operation timed out|failed to resolve",
    re.IGNORECASE,
)


def tr(text: str, **kwargs: Any) -> str:
    locale = _locale_override or ""
    if not locale:
        for key in ("LC_ALL", "LC_MESSAGES", "LANG"):
            locale = os.environ.get(key, "").strip()
            if locale:
                break
    locale = locale.split("@", 1)[0].split(".", 1)[0].replace("-", "_")
    parts = locale.split("_")
    locale = "_".join([parts[0].lower()] + [part.upper() for part in parts[1:]])
    values = UI_TRANSLATIONS.get(text, {"en": text})
    translated = values.get(locale) or values.get(locale.split("_")[0]) or values.get("en") or next(iter(values.values()), text)
    return translated.format(**kwargs) if kwargs else translated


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
        raise RuntimeError(tr("Error evaluating Nix: {detail}", detail=proc.stderr.strip()))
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
    raise TypeError(tr("Unsupported Nix type: {detail}", detail=type(val).__name__))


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
) -> tuple[dict[str, Any], bool]:
    valid_modules = set(all_module_ids)
    replace_sel = plan.get("replaceSelection")
    if isinstance(replace_sel, dict):
        raw_mods = replace_sel.get("selectedApps", [])
        raw_pkgs = replace_sel.get("extraPackages", [])
        if not isinstance(raw_mods, list) or not isinstance(raw_pkgs, list):
            raise ValueError("replaceSelection must contain selectedApps and extraPackages lists.")
        new_modules = dedupe_preserve([str(x) for x in raw_mods])
        new_extra = dedupe_preserve([str(x) for x in raw_pkgs])
        for m in new_modules:
            if valid_modules and m not in valid_modules:
                raise ValueError(tr("Unknown catalog module: {m}", m=m))
        for p in new_extra:
            if not ATTR_RE.match(p):
                raise ValueError(tr("Invalid Nixpkgs package name: {p}", p=p))
        updated = dict(current)
        updated["includeApps"] = len(new_modules) > 0
        updated["selectedApps"] = new_modules
        updated["extraPackages"] = new_extra
        return updated, True

    add_modules = [str(x) for x in plan.get("addModules", [])]
    remove_modules = set(str(x) for x in plan.get("removeModules", []))
    add_packages = [str(x) for x in plan.get("addPackages", [])]
    remove_packages = set(str(x) for x in plan.get("removePackages", []))

    if not add_modules and not remove_modules and not add_packages and not remove_packages:
        return dict(current), False

    for m in add_modules:
        if valid_modules and m not in valid_modules:
            raise ValueError(tr("Unknown catalog module: {m}", m=m))
    for p in add_packages:
        if not ATTR_RE.match(p):
            raise ValueError(tr("Invalid Nixpkgs package name: {p}", p=p))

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
    return updated, True


def compute_updated_pins(
    current_pins: dict[str, Any],
    plan: dict[str, Any],
) -> tuple[dict[str, Any], bool]:
    pins_update = plan.get("pinsUpdate")
    remove_modules = [str(x) for x in plan.get("removeModules", [])]
    remove_packages = [str(x) for x in plan.get("removePackages", [])]

    changed = False
    updated = validate_pins_data(current_pins)

    if isinstance(pins_update, dict):
        if "replacePins" in pins_update:
            updated = validate_pins_data(pins_update["replacePins"])
            changed = True
        else:
            if "setNixpkgs" in pins_update:
                npx = pins_update["setNixpkgs"]
                if npx is None:
                    updated["nixpkgs"] = None
                elif is_valid_pin(npx):
                    updated["nixpkgs"] = {"rev": npx["rev"], "sha256": npx["sha256"]}
                else:
                    raise ValueError("Invalid setNixpkgs pin.")
                changed = True

            if pins_update.get("clearAutoHolds"):
                holds = updated.get("holds", {})
                to_drop = [k for k, v in holds.items() if isinstance(v, dict) and v.get("reason") == "auto"]
                for k in to_drop:
                    holds.pop(k, None)
                    changed = True

            for key in pins_update.get("removeHolds", []) or []:
                if key in updated["holds"]:
                    updated["holds"].pop(key, None)
                    changed = True

            set_holds = pins_update.get("setHolds")
            if isinstance(set_holds, dict):
                for key, val in set_holds.items():
                    if not isinstance(key, str) or not (key.startswith("module:") or key.startswith("package:")):
                        raise ValueError(f"Invalid hold key: {key}")
                    if not is_valid_pin(val):
                        raise ValueError(f"Invalid hold pin for {key}")
                    reason = val.get("reason", "manual")
                    if reason not in ("manual", "auto"):
                        reason = "manual"
                    updated["holds"][key] = {
                        "rev": val["rev"],
                        "sha256": val["sha256"],
                        "reason": reason,
                        "pinnedAt": str(val.get("pinnedAt") or now_iso()),
                        "version": str(val.get("version") or ""),
                    }
                    changed = True

            rec = pins_update.get("recordHistory")
            if isinstance(rec, dict) and is_valid_pin(rec):
                record_history_entry(
                    updated,
                    rec["rev"],
                    rec["sha256"],
                    rec.get("versions") if isinstance(rec.get("versions"), dict) else None,
                    rec.get("date") if isinstance(rec.get("date"), str) else None,
                )
                changed = True

    # Clean up holds for apps being removed
    for m in remove_modules:
        if f"module:{m}" in updated["holds"]:
            updated["holds"].pop(f"module:{m}", None)
            changed = True
    for p in remove_packages:
        if f"package:{p}" in updated["holds"]:
            updated["holds"].pop(f"package:{p}", None)
            changed = True

    return updated, changed


def write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    tmp_fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def run_rebuild(flake: str) -> tuple[int, str]:
    print(tr("Running nixos-rebuild switch --impure --flake {flake}...", flake=flake), flush=True)
    proc = subprocess.Popen(
        ["nixos-rebuild", "switch", "--impure", "--flake", flake],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    chunks: list[str] = []
    for line in proc.stdout:
        print(line, end="", flush=True)
        chunks.append(line)
    rc = proc.wait()
    return rc, "".join(chunks)[-65536:]


def detect_failing_candidates(
    new_pin: dict[str, str],
    candidates: list[dict[str, Any]],
    build_output: str,
) -> list[dict[str, Any]]:
    # Prioritize candidates whose attr or name appears in the error output
    lower_out = build_output.lower()
    hinted: list[dict[str, Any]] = []
    others: list[dict[str, Any]] = []
    for c in candidates:
        attr = str(c.get("attr") or "")
        leaf = attr.split(".")[-1].lower() if attr else ""
        if leaf and leaf in lower_out:
            hinted.append(c)
        else:
            others.append(c)

    failing: list[dict[str, Any]] = []
    for c in hinted + others:
        attr = str(c.get("attr") or "")
        if not attr:
            continue
        ok, _err = test_build_app_at_pin(new_pin, attr)
        if not ok:
            failing.append(c)
    return failing


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply dvilOS Store package and pin changes.")
    parser.add_argument("plan", help="Path to JSON plan file")
    parser.add_argument(
        "--local-nix",
        default="/etc/dvilos/local.nix",
        help="Path to local.nix (default: /etc/dvilos/local.nix)",
    )
    parser.add_argument(
        "--pins-json",
        default=str(PINS_PATH),
        help="Path to apps-pins.json (default: /etc/dvilos/apps-pins.json)",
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
        help="Validate configuration without running nixos-rebuild",
    )
    args = parser.parse_args()

    local_path = Path(args.local_nix)
    pins_path = Path(args.pins_json)
    catalog_path = Path(args.catalog_nix)
    plan_path = Path(args.plan)

    if not local_path.exists():
        print(tr("Error: {local_path} does not exist. Are you in Live Mode?", local_path=local_path), file=sys.stderr, flush=True)
        return 1
    if not plan_path.exists():
        print(tr("Error: changes file {plan_path} not found.", plan_path=plan_path), file=sys.stderr, flush=True)
        return 1

    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        global _locale_override
        if isinstance(plan, dict) and isinstance(plan.get("locale"), str):
            _locale_override = plan["locale"]
        current_local = run_nix_json(f"import {local_path}")
        if not isinstance(current_local, dict):
            raise ValueError(tr("local.nix must return a Nix attribute set."))
        all_module_ids = load_catalog_module_ids(catalog_path)
        updated_local, local_changed = compute_updated_local(current_local, all_module_ids, plan)
        rendered_local = format_nix(updated_local) + "\n" if local_changed else None

        pins_existed = pins_path.exists()
        current_pins = load_apps_pins(pins_path)
        updated_pins, pins_changed = compute_updated_pins(current_pins, plan)
    except Exception as exc:
        print(tr("Error preparing configuration: {exc}", exc=exc), file=sys.stderr, flush=True)
        return 1

    # Validate local.nix syntax in a temp file before touching live files
    tmp_local: Path | None = None
    if local_changed and rendered_local is not None:
        tmp_fd, tmp_name = tempfile.mkstemp(prefix=".local.nix.", dir=str(local_path.parent))
        tmp_local = Path(tmp_name)
        try:
            with os.fdopen(tmp_fd, "w", encoding="utf-8") as fh:
                fh.write(rendered_local)
            os.chmod(tmp_local, 0o644)
            parse = subprocess.run(
                ["nix-instantiate", "--parse", str(tmp_local)],
                capture_output=True,
                text=True,
            )
            if parse.returncode != 0:
                print(tr("Syntax error in the new local.nix: {detail}", detail=parse.stderr.strip()), file=sys.stderr, flush=True)
                tmp_local.unlink(missing_ok=True)
                return 1
        except Exception as exc:
            tmp_local.unlink(missing_ok=True)
            print(tr("Error writing temporary configuration: {exc}", exc=exc), file=sys.stderr, flush=True)
            return 1

    local_backup = local_path.with_suffix(".nix.bak")
    pins_backup = pins_path.with_suffix(".json.bak")

    def restore_backups() -> None:
        print(tr("\nError applying changes. Restoring previous configuration..."), file=sys.stderr, flush=True)
        if local_changed and local_backup.exists():
            shutil.copy2(local_backup, local_path)
            local_backup.unlink(missing_ok=True)
        if pins_changed:
            if pins_existed and pins_backup.exists():
                shutil.copy2(pins_backup, pins_path)
                pins_backup.unlink(missing_ok=True)
            elif not pins_existed:
                pins_path.unlink(missing_ok=True)
        print(tr("Previous configuration was restored successfully."), file=sys.stderr, flush=True)

    def cleanup_backups() -> None:
        local_backup.unlink(missing_ok=True)
        pins_backup.unlink(missing_ok=True)

    if local_changed and tmp_local is not None:
        shutil.copy2(local_path, local_backup)
        os.replace(tmp_local, local_path)
        print(tr("Configuration updated in {local_path}.", local_path=local_path), flush=True)

    if pins_changed:
        if pins_existed:
            shutil.copy2(pins_path, pins_backup)
        write_json_atomic(pins_path, updated_pins)
        print(tr("Pins updated in {pins_path}.", pins_path=pins_path), flush=True)

    if args.dry_run:
        cleanup_backups()
        print(tr("--dry-run mode: syntax validated successfully without rebuilding the system."), flush=True)
        return 0

    if plan.get("skipRebuild") and not local_changed:
        cleanup_backups()
        print(f"DVILOS_APPLY_RESULT:{json.dumps({'status': 'ok', 'autoHeld': []})}", flush=True)
        print(tr("\nChanges applied successfully!"), flush=True)
        return 0

    rc, output = run_rebuild(args.flake)
    if rc == 0:
        cleanup_backups()
        if isinstance(plan.get("pinsUpdate"), dict):
            print(f"DVILOS_APPLY_RESULT:{json.dumps({'status': 'ok', 'autoHeld': []})}", flush=True)
        print(tr("\nChanges applied successfully!"), flush=True)
        return 0

    # Auto-hold on failure during "Update all"
    pins_update = plan.get("pinsUpdate") if isinstance(plan.get("pinsUpdate"), dict) else {}
    new_pin = pins_update.get("setNixpkgs")
    candidates = pins_update.get("autoHoldCandidates") or []
    if (
        pins_update.get("autoHoldOnFailure")
        and is_valid_pin(new_pin)
        and isinstance(candidates, list)
        and candidates
        and not NETWORK_ERROR_RE.search(output)
    ):
        print(tr("\nUpdate failed. Checking which application caused the error..."), flush=True)
        failing = detect_failing_candidates(new_pin, candidates, output)
        if not failing:
            print(tr("Could not isolate a single failing application."), file=sys.stderr, flush=True)
            restore_backups()
            return rc

        auto_held_summary: list[dict[str, str]] = []
        for item in failing:
            key = str(item.get("key") or "")
            name = str(item.get("name") or key)
            prev_pin = item.get("prevPin")
            prev_ver = str(item.get("prevVersion") or "")
            if key and is_valid_pin(prev_pin):
                updated_pins["holds"][key] = {
                    "rev": prev_pin["rev"],
                    "sha256": prev_pin["sha256"],
                    "reason": "auto",
                    "pinnedAt": now_iso(),
                    "version": prev_ver,
                }
                auto_held_summary.append({"key": key, "name": name, "version": prev_ver})
                print(
                    tr("Holding {name} at its current version ({version}) and retrying update...", name=name, version=prev_ver or "?"),
                    flush=True,
                )

        if auto_held_summary:
            write_json_atomic(pins_path, updated_pins)
            rc2, _out2 = run_rebuild(args.flake)
            if rc2 == 0:
                cleanup_backups()
                payload = {"status": "partial", "autoHeld": auto_held_summary}
                print(f"DVILOS_APPLY_RESULT:{json.dumps(payload, ensure_ascii=False)}", flush=True)
                print(tr("\nUpdate applied with held applications."), flush=True)
                return 0
            rc = rc2

    restore_backups()
    return rc


if __name__ == "__main__":
    sys.exit(main())
