#!/usr/bin/env python3
"""Shared helpers for dvilOS Store machine-local nixpkgs pinning and version checks."""

from __future__ import annotations

import json
import re
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PINS_PATH = Path("/etc/dvilos/apps-pins.json")
FLAKE_LOCK_PATH = Path("/etc/nixos/flake.lock")
UPDATES_CACHE_FILE = Path.home() / ".cache" / "dvilos-store" / "updates-status.json"
CHANNEL_REV_URL = "https://channels.nixos.org/nixos-unstable/git-revision"
MAX_HISTORY_ENTRIES = 30

VALID_REV_RE = re.compile(r"^[0-9a-f]{40}$")
VALID_SHA256_RE = re.compile(r"^(sha256-[A-Za-z0-9+/=]{43,44}|[0-9a-z]{52}|[0-9a-f]{64})$")
ATTR_RE = re.compile(r"^[A-Za-z0-9_+'-]+(\.[A-Za-z0-9_+'-]+)*$")

# Mapping from dvilOS catalog module ID to the primary Nixpkgs attribute used for
# version display and per-app build verification.
# Modules not listed here (grok-bot, autofirma) are managed by the base OS or a
# dedicated flake input rather than the Store nixpkgs pin.
MODULE_VERSION_ATTRS: dict[str, str] = {
    "firefox": "firefox",
    "chrome": "google-chrome",
    "cursor": "code-cursor",
    "zed": "zed-editor",
    "docker": "docker-compose",
    "gitnuro": "gitnuro",
    "filezilla": "filezilla",
    "beekeeper-studio": "beekeeper-studio",
    "postman": "postman",
    "telegram": "telegram-desktop",
    "thunderbird": "thunderbird",
    "libreoffice": "libreoffice-qt6",
    "kde-utilities": "kdePackages.okular",
    "motrix": "motrix",
    "vorta": "vorta",
    "spotify": "spotify",
    "vlc": "vlc",
    "virt-manager": "virt-manager",
}


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def is_valid_pin(pin: Any) -> bool:
    if not isinstance(pin, dict):
        return False
    rev = pin.get("rev")
    sha256 = pin.get("sha256")
    return (
        isinstance(rev, str)
        and bool(VALID_REV_RE.match(rev))
        and isinstance(sha256, str)
        and bool(VALID_SHA256_RE.match(sha256))
    )


def attr_for_app_key(app_key: str) -> str | None:
    if app_key.startswith("module:"):
        return MODULE_VERSION_ATTRS.get(app_key[len("module:"):])
    if app_key.startswith("package:"):
        attr = app_key[len("package:"):]
        return attr if ATTR_RE.match(attr) else None
    return None


def default_pins_data() -> dict[str, Any]:
    return {
        "version": 1,
        "nixpkgs": None,
        "holds": {},
        "history": [],
    }


def load_apps_pins(path: Path = PINS_PATH) -> dict[str, Any]:
    base = default_pins_data()
    if not path.exists():
        return base
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return base
    if not isinstance(raw, dict):
        return base
    if is_valid_pin(raw.get("nixpkgs")):
        base["nixpkgs"] = {
            "rev": raw["nixpkgs"]["rev"],
            "sha256": raw["nixpkgs"]["sha256"],
        }
    holds = raw.get("holds")
    if isinstance(holds, dict):
        clean_holds: dict[str, dict[str, Any]] = {}
        for key, val in holds.items():
            if isinstance(key, str) and is_valid_pin(val):
                clean_holds[key] = {
                    "rev": val["rev"],
                    "sha256": val["sha256"],
                    "reason": val.get("reason") if val.get("reason") in ("manual", "auto") else "manual",
                    "pinnedAt": str(val.get("pinnedAt") or ""),
                    "version": str(val.get("version") or ""),
                }
        base["holds"] = clean_holds
    history = raw.get("history")
    if isinstance(history, list):
        clean_hist: list[dict[str, Any]] = []
        for entry in history:
            if is_valid_pin(entry):
                versions = entry.get("versions")
                clean_versions = (
                    {str(k): str(v) for k, v in versions.items() if isinstance(k, str) and isinstance(v, str)}
                    if isinstance(versions, dict)
                    else {}
                )
                clean_hist.append({
                    "rev": entry["rev"],
                    "sha256": entry["sha256"],
                    "date": str(entry.get("date") or ""),
                    "versions": clean_versions,
                })
        base["history"] = clean_hist[:MAX_HISTORY_ENTRIES]
    return base


def validate_pins_data(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ValueError("apps-pins data must be a JSON object.")
    out = default_pins_data()
    npx = data.get("nixpkgs")
    if npx is not None:
        if not is_valid_pin(npx):
            raise ValueError("Invalid nixpkgs pin (expected 40-char rev and sha256).")
        out["nixpkgs"] = {"rev": npx["rev"], "sha256": npx["sha256"]}

    holds = data.get("holds", {})
    if not isinstance(holds, dict):
        raise ValueError("holds must be a JSON object.")
    for key, val in holds.items():
        if not isinstance(key, str) or not (key.startswith("module:") or key.startswith("package:")):
            raise ValueError(f"Invalid hold app key: {key}")
        if not is_valid_pin(val):
            raise ValueError(f"Invalid hold pin for {key}")
        reason = val.get("reason", "manual")
        if reason not in ("manual", "auto"):
            reason = "manual"
        out["holds"][key] = {
            "rev": val["rev"],
            "sha256": val["sha256"],
            "reason": reason,
            "pinnedAt": str(val.get("pinnedAt") or now_iso()),
            "version": str(val.get("version") or ""),
        }

    history = data.get("history", [])
    if not isinstance(history, list):
        raise ValueError("history must be a JSON list.")
    seen_revs: set[str] = set()
    for entry in history:
        if not is_valid_pin(entry):
            continue
        rev = entry["rev"]
        if rev in seen_revs:
            continue
        seen_revs.add(rev)
        versions = entry.get("versions")
        clean_versions = (
            {str(k): str(v) for k, v in versions.items() if isinstance(k, str) and isinstance(v, str)}
            if isinstance(versions, dict)
            else {}
        )
        out["history"].append({
            "rev": rev,
            "sha256": entry["sha256"],
            "date": str(entry.get("date") or ""),
            "versions": clean_versions,
        })
    out["history"] = out["history"][:MAX_HISTORY_ENTRIES]
    return out


def read_base_nixpkgs_pin(lock_path: Path = FLAKE_LOCK_PATH) -> dict[str, str] | None:
    if not lock_path.exists():
        return None
    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        nodes = lock.get("nodes", {})
        root_node = nodes.get(lock.get("root", "root"), {})
        npx_key = root_node.get("inputs", {}).get("nixpkgs")
        if isinstance(npx_key, list) and npx_key:
            npx_key = npx_key[0]
        locked = nodes.get(npx_key, {}).get("locked", {})
        rev = locked.get("rev")
        nar_hash = locked.get("narHash")
        pin = {"rev": rev, "sha256": nar_hash}
        return pin if is_valid_pin(pin) else None
    except Exception:
        return None


def effective_pin_for(
    pins: dict[str, Any],
    app_key: str,
    base_pin: dict[str, str] | None,
) -> tuple[dict[str, str] | None, dict[str, Any] | None]:
    holds = pins.get("holds") or {}
    hold = holds.get(app_key)
    if is_valid_pin(hold):
        return {"rev": hold["rev"], "sha256": hold["sha256"]}, hold
    npx = pins.get("nixpkgs")
    if is_valid_pin(npx):
        return {"rev": npx["rev"], "sha256": npx["sha256"]}, None
    if is_valid_pin(base_pin):
        return {"rev": base_pin["rev"], "sha256": base_pin["sha256"]}, None
    return None, None


def record_history_entry(
    pins: dict[str, Any],
    rev: str,
    sha256: str,
    versions: dict[str, str] | None = None,
    date: str | None = None,
) -> None:
    if not is_valid_pin({"rev": rev, "sha256": sha256}):
        return
    history = pins.setdefault("history", [])
    existing_versions: dict[str, str] = {}
    new_history: list[dict[str, Any]] = []
    for entry in history:
        if isinstance(entry, dict) and entry.get("rev") == rev:
            if isinstance(entry.get("versions"), dict):
                existing_versions.update({str(k): str(v) for k, v in entry["versions"].items()})
        else:
            new_history.append(entry)
    if versions:
        for k, v in versions.items():
            if v:
                existing_versions[str(k)] = str(v)
    new_history.insert(0, {
        "rev": rev,
        "sha256": sha256,
        "date": date or now_iso(),
        "versions": existing_versions,
    })
    pins["history"] = new_history[:MAX_HISTORY_ENTRIES]


def fetch_latest_unstable_rev(timeout: float = 15.0) -> str:
    req = urllib.request.Request(
        CHANNEL_REV_URL,
        headers={"User-Agent": "dvilOS-Store/1.1"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        rev = resp.read().decode("utf-8").strip()
    if not VALID_REV_RE.match(rev):
        raise RuntimeError(f"Unexpected nixos-unstable revision: {rev!r}")
    return rev


def prefetch_nixpkgs_rev(rev: str, timeout: int = 180) -> dict[str, str]:
    if not VALID_REV_RE.match(rev):
        raise ValueError(f"Invalid nixpkgs rev: {rev!r}")
    proc = subprocess.run(
        ["nix", "flake", "prefetch", "--json", f"github:NixOS/nixpkgs/{rev}"],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout).strip() or f"nix flake prefetch failed ({proc.returncode})")
    data = json.loads(proc.stdout)
    sha256 = data.get("hash")
    if not isinstance(sha256, str) or not VALID_SHA256_RE.match(sha256):
        raise RuntimeError("nix flake prefetch did not return a valid hash.")
    return {"rev": rev, "sha256": sha256}


def _nix_escape(s: str) -> str:
    return (
        '"'
        + s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("${", "\\${")
        + '"'
    )


def eval_versions_for_pin(
    pin: dict[str, str],
    attrs_by_key: dict[str, str],
    timeout: int = 90,
) -> dict[str, str | None]:
    if not attrs_by_key:
        return {}
    if not is_valid_pin(pin):
        raise ValueError("Invalid nixpkgs pin for version evaluation.")
    attr_lines = []
    for key, attr in attrs_by_key.items():
        if not ATTR_RE.match(attr):
            continue
        parts = " ".join(_nix_escape(p) for p in attr.split("."))
        attr_lines.append(f"  {_nix_escape(key)} = getVer [ {parts} ];")
    if not attr_lines:
        return {}

    expr = f"""
let
  src = builtins.fetchTarball {{
    url = "https://github.com/NixOS/nixpkgs/archive/{pin['rev']}.tar.gz";
    sha256 = {_nix_escape(pin['sha256'])};
  }};
  pkgs = import src {{
    system = builtins.currentSystem;
    config = {{ allowUnfree = true; }};
  }};
  getVer = path:
    let
      res = builtins.tryEval (
        let
          pkg = pkgs.lib.attrByPath path null pkgs;
        in
        if pkg != null && pkgs.lib.isDerivation pkg
        then pkgs.lib.getVersion pkg
        else null
      );
    in
    if res.success then res.value else null;
in
{{
{chr(10).join(attr_lines)}
}}
"""
    proc = subprocess.run(
        ["nix", "eval", "--impure", "--json", "--expr", expr],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout).strip() or f"nix eval failed ({proc.returncode})")
    raw = json.loads(proc.stdout)
    return {str(k): (str(v) if isinstance(v, str) and v else None) for k, v in raw.items()}


def test_build_app_at_pin(pin: dict[str, str], attr: str, timeout: int = 300) -> tuple[bool, str]:
    if not is_valid_pin(pin) or not ATTR_RE.match(attr):
        return False, "Invalid pin or attribute"
    parts = " ".join(_nix_escape(p) for p in attr.split("."))
    expr = f"""
let
  src = builtins.fetchTarball {{
    url = "https://github.com/NixOS/nixpkgs/archive/{pin['rev']}.tar.gz";
    sha256 = {_nix_escape(pin['sha256'])};
  }};
  pkgs = import src {{
    system = builtins.currentSystem;
    config = {{ allowUnfree = true; }};
  }};
in
pkgs.lib.attrByPath [ {parts} ] (throw "Missing attribute {attr}") pkgs
"""
    proc = subprocess.run(
        ["nix", "build", "--no-link", "--impure", "--expr", expr],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if proc.returncode == 0:
        return True, ""
    return False, (proc.stderr or proc.stdout).strip()
