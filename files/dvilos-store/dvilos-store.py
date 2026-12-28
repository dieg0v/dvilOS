#!/usr/bin/env python3
"""dvilOS Store — Minimal native Qt6 application store for dvilOS."""

from __future__ import annotations

import base64
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QLocale, QProcess, QSize, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

CATALOG_URL = "https://raw.githubusercontent.com/dieg0v/dvilOS-store/main/catalog.json"
CACHE_DIR = Path.home() / ".cache" / "dvilos-store"
CACHE_FILE = CACHE_DIR / "catalog.json"
LOCAL_NIX = Path("/etc/dvilos/local.nix")
CATALOG_NIX = Path("/etc/nixos/modules/apps-catalog.nix")
LIVE_MARKER = Path("/etc/dvilos-live")
NIXOS_SEARCH_SITE = "https://search.nixos.org"
# Public read-only search configuration published by the official search.nixos.org frontend.
NIXOS_SEARCH_CONFIG = {
    "version": "53",
    "username": "aWVSALXpZv",
    "password": "X8gPHnzL52wFEekuxsfQ9cSh",
}
NIXOS_SEARCH_TIMEOUT = 10
LOCAL_SEARCH_TIMEOUT = 180

ATTR_RE = re.compile(r"^[A-Za-z0-9_+'-]+(\.[A-Za-z0-9_+'-]+)*$")


UI_TRANSLATIONS: dict[str, dict[str, str]] = {
    "Installed apps": {"en": "Installed", "es": "Instaladas"},
    "Invalid catalog.json format": {"en": "Invalid catalog.json format", "es": "Formato de catalog.json no válido"},
    "Catalog updated from GitHub": {"en": "Catalog updated from GitHub", "es": "Catálogo actualizado desde GitHub"},
    "Could not complete the Nixpkgs search.": {"en": "Could not complete the Nixpkgs search.", "es": "No se pudo completar la búsqueda en Nixpkgs."},
    "No description": {"en": "No description", "es": "Sin descripción"},
    "The Nixpkgs search timed out.": {"en": "The Nixpkgs search timed out.", "es": "La búsqueda en Nixpkgs ha superado el tiempo de espera."},
    "Applying changes in dvilOS": {"en": "Applying changes in dvilOS", "es": "Aplicando cambios en dvilOS"},
    "Requesting authorization and preparing nixos-rebuild…": {"en": "Requesting authorization and preparing nixos-rebuild…", "es": "Solicitando autorización y preparando nixos-rebuild…"},
    "Close": {"en": "Close", "es": "Cerrar"},
    "Rebuilding the system with nixos-rebuild…": {"en": "Rebuilding the system with nixos-rebuild…", "es": "Reconstruyendo el sistema con nixos-rebuild…"},
    "Could not start pkexec / dvilos-store-apply.": {"en": "Could not start pkexec / dvilos-store-apply.", "es": "No se pudo iniciar pkexec / dvilos-store-apply."},
    "Changes applied successfully.": {"en": "Changes applied successfully.", "es": "Cambios aplicados correctamente."},
    "Authorization canceled by the user.": {"en": "Authorization canceled by the user.", "es": "Autorización cancelada por el usuario."},
    "Error applying changes (code {exit_code}). The previous configuration was restored.": {"en": "Error applying changes (code {exit_code}). The previous configuration was restored.", "es": "Error al aplicar cambios (código {exit_code}). Se restauró la configuración anterior."},
    "Catalog": {"en": "Catalog", "es": "Catálogo"},
    "Installed": {"en": "Installed", "es": "Instalada"},
    "Nixpkgs (Advanced)": {"en": "Nixpkgs (Advanced)", "es": "Nixpkgs (avanzado)"},
    "Filter applications…": {"en": "Filter applications…", "es": "Filtrar aplicaciones…"},
    "Refresh": {"en": "Refresh", "es": "Actualizar"},
    "Live Mode: changes exist only in RAM and are lost on restart. You can use Try to test apps; install dvilOS to install them permanently.": {"en": "Live Mode: changes exist only in RAM and are lost on restart. You can use Try to test apps; install dvilOS to install them permanently.", "es": "Modo Live: los cambios viven solo en memoria RAM y se borran al reiniciar. Puedes usar Probar para trastear apps; instala dvilOS para instalarlas de forma permanente."},
    "Search for a Nixpkgs package (e.g. obsidian, gimp, audacity, blender)…": {"en": "Search for a Nixpkgs package (e.g. obsidian, gimp, audacity, blender)…", "es": "Buscar paquete en Nixpkgs (ej. obsidian, gimp, audacity, blender)…"},
    "Search": {"en": "Search", "es": "Buscar"},
    "Search for any Nixpkgs package to try it immediately or add it to extraPackages.": {"en": "Search for any Nixpkgs package to try it immediately or add it to extraPackages.", "es": "Busca cualquier paquete de Nixpkgs para probarlo al momento o añadirlo a extraPackages."},
    "Discard": {"en": "Discard", "es": "Descartar"},
    "Apply changes": {"en": "Apply changes", "es": "Aplicar cambios"},
    "Ready": {"en": "Ready", "es": "Listo"},
    "Local catalog loaded ({count} applications)": {"en": "Local catalog loaded ({count} applications)", "es": "Catálogo local cargado ({count} aplicaciones)"},
    "Updating catalog from GitHub…": {"en": "Updating catalog from GitHub…", "es": "Actualizando catálogo desde GitHub…"},
    "{msg} ({count} applications)": {"en": "{msg} ({count} applications)", "es": "{msg} ({count} aplicaciones)"},
    "Cannot connect to GitHub; using local catalog ({count} applications)": {"en": "Cannot connect to GitHub; using local catalog ({count} applications)", "es": "Sin conexión a GitHub; usando catálogo local ({count} aplicaciones)"},
    "Could not update the catalog ({err}); using local copy.": {"en": "Could not update the catalog ({err}); using local copy.", "es": "No se pudo actualizar el catálogo ({err}); usando copia local."},
    "Downloading and opening {label} (nix run nixpkgs#{attr})…": {"en": "Downloading and opening {label} (nix run nixpkgs#{attr})…", "es": "Descargando y abriendo {label} (nix run nixpkgs#{attr})…"},
    "Opening…": {"en": "Opening…", "es": "Abriendo…"},
    "Downloading or running {name}…": {"en": "Downloading or running {name}…", "es": "Descargando o ejecutando {name}…"},
    "Could not start trial of {label} ({err}).": {"en": "Could not start trial of {label} ({err}).", "es": "No se pudo iniciar la prueba de {label} ({err})."},
    "Trial of {label} closed.": {"en": "Trial of {label} closed.", "es": "Prueba de {label} cerrada."},
    "code {code}": {"en": "code {code}", "es": "código {code}"},
    "Trial of {label} finished ({tail}).": {"en": "Trial of {label} finished ({tail}).", "es": "Prueba de {label} finalizada ({tail})."},
    "Pending installation": {"en": "Pending installation", "es": "Pendiente de instalar"},
    "Pending removal": {"en": "Pending removal", "es": "Pendiente de quitar"},
    "Try": {"en": "Try", "es": "Probar"},
    "Try without installing (nix run nixpkgs#{try_attr})": {"en": "Try without installing (nix run nixpkgs#{try_attr})", "es": "Probar sin instalar (nix run nixpkgs#{try_attr})"},
    "Cancel": {"en": "Cancel", "es": "Cancelar"},
    "Remove": {"en": "Remove", "es": "Quitar"},
    "Install": {"en": "Install", "es": "Instalar"},
    "Not available in Live Mode. Install dvilOS to install applications.": {"en": "Not available in Live Mode. Install dvilOS to install applications.", "es": "No disponible en modo Live. Instala dvilOS para instalar aplicaciones."},
    "No applications found matching this filter.": {"en": "No applications found matching this filter.", "es": "No se encontraron aplicaciones con ese filtro."},
    "Additional Nixpkgs package installed in extraPackages.": {"en": "Additional Nixpkgs package installed in extraPackages.", "es": "Paquete adicional de Nixpkgs instalado en extraPackages."},
    "No additional applications installed yet.": {"en": "No additional applications installed yet.", "es": "No hay aplicaciones adicionales instaladas todavía."},
    "Searching Nixpkgs for \"{query}\"…": {"en": "Searching Nixpkgs for \"{query}\"…", "es": "Buscando «{query}» en Nixpkgs…"},
    "{count} results for \"{query}\" in Nixpkgs.": {"en": "{count} results for \"{query}\" in Nixpkgs.", "es": "{count} resultados para «{query}» en Nixpkgs."},
    "No packages found for \"{query}\".": {"en": "No packages found for \"{query}\".", "es": "No se encontraron paquetes para «{query}»."},
    "Error searching Nixpkgs: {err}": {"en": "Error searching Nixpkgs: {err}", "es": "Error al buscar en Nixpkgs: {err}"},
    "{add_count} to install": {"en": "{add_count} to install", "es": "{add_count} para instalar"},
    "{rem_count} to remove": {"en": "{rem_count} to remove", "es": "{rem_count} para quitar"},
    "System updated successfully.": {"en": "System updated successfully.", "es": "Sistema actualizado correctamente."},
    "All": {"en": "All", "es": "Todas"},
    "Other": {"en": "Other", "es": "Otras"},
    "dvilOS Store": {"en": "dvilOS Store", "es": "dvilOS Store"},
    "Online search is unavailable. Searching local Nixpkgs; this may take a few minutes…": {"en": "Online search is unavailable. Searching local Nixpkgs; this may take a few minutes…", "es": "La búsqueda en línea no está disponible. Buscando en Nixpkgs local; puede tardar unos minutos…"},
    "Results from local Nixpkgs (online search unavailable).": {"en": "Results from local Nixpkgs (online search unavailable).", "es": "Resultados de Nixpkgs local (búsqueda en línea no disponible)."},
}


def normalize_locale(value: str) -> str:
    value = value.strip().split("@", 1)[0].split(".", 1)[0].replace("-", "_")
    parts = value.split("_")
    if not parts[0]:
        return ""
    normalized = [parts[0].lower()]
    for part in parts[1:]:
        if len(part) == 4 and part.isalpha():
            normalized.append(part.title())
        elif len(part) == 2 and part.isalpha():
            normalized.append(part.upper())
        else:
            normalized.append(part)
    return "_".join(normalized)


def detect_locale() -> list[str]:
    locale = ""
    for key in ("LC_ALL", "LC_MESSAGES", "LANG"):
        locale = normalize_locale(os.environ.get(key, ""))
        if locale:
            break
    if not locale:
        locale = normalize_locale(QLocale.system().name())
    if not locale:
        return ["en"]
    base = locale.split("_", 1)[0]
    return [locale] if locale == base else [locale, base]


def resolve_text(value: Any, locale_candidates: list[str] | None = None) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        candidates = detect_locale() if locale_candidates is None else locale_candidates
        available: dict[str, str] = {}
        for key, text in value.items():
            if isinstance(key, str) and isinstance(text, str) and text.strip():
                available.setdefault(normalize_locale(key), text)
        for candidate in [*candidates, "en"]:
            normalized = normalize_locale(candidate)
            for key in (normalized, normalized.split("_", 1)[0]):
                if key in available:
                    return available[key]
        return next(iter(available.values()), "")
    return "" if value is None else str(value)


def tr(text: str, **kwargs: Any) -> str:
    translated = resolve_text(UI_TRANSLATIONS.get(text, text), detect_locale())
    return translated.format(**kwargs) if kwargs else translated



def fallback_catalog_path() -> Path:
    env_path = os.environ.get("DVILOS_STORE_FALLBACK_CATALOG")
    if env_path and Path(env_path).exists():
        return Path(env_path)
    return Path(__file__).resolve().parent / "catalog.json"


def is_live_mode() -> bool:
    return LIVE_MARKER.exists() or not LOCAL_NIX.exists()


def pkexec_bin() -> str:
    wrapper = "/run/wrappers/bin/pkexec"
    if os.path.exists(wrapper):
        return wrapper
    return "pkexec"


def apply_helper_bin() -> str:
    env_bin = os.environ.get("DVILOS_STORE_APPLY_BIN")
    if env_bin and os.path.exists(env_bin):
        return env_bin
    sys_bin = "/run/current-system/sw/bin/dvilos-store-apply"
    if os.path.exists(sys_bin):
        return sys_bin
    return "dvilos-store-apply"


def run_nix_json(expr: str) -> Any:
    proc = subprocess.run(
        ["nix-instantiate", "--eval", "--strict", "--json", "--expr", expr],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip())
    return json.loads(proc.stdout)


def load_installed_state() -> tuple[set[str], set[str]]:
    """Return (active_modules, extra_packages)."""
    if is_live_mode():
        return ({"firefox"}, set())

    all_ids: list[str] = []
    if CATALOG_NIX.exists():
        try:
            all_ids = [
                str(x)
                for x in run_nix_json(
                    f'let c = import {CATALOG_NIX}; '
                    'in builtins.concatMap (cat: map (a: a.id) cat.apps) c'
                )
            ]
        except Exception:
            all_ids = []

    try:
        local = run_nix_json(f"import {LOCAL_NIX}")
    except Exception:
        return (set(), set())

    if "selectedApps" in local and isinstance(local["selectedApps"], list):
        active_modules = {str(x) for x in local["selectedApps"]}
    else:
        include_apps = local.get("includeApps", True)
        active_modules = set(all_ids) if include_apps else set()

    extra = local.get("extraPackages", [])
    extra_packages = {str(x) for x in extra} if isinstance(extra, list) else set()
    return (active_modules, extra_packages)


def resolve_icon(name: str | None) -> QIcon:
    if name:
        icon = QIcon.fromTheme(name)
        if not icon.isNull():
            return icon
    for fallback in ("application-x-executable", "system-software-install", "package-x-generic"):
        icon = QIcon.fromTheme(fallback)
        if not icon.isNull():
            return icon
    return QIcon()


class CatalogFetchThread(QThread):
    loaded = pyqtSignal(dict, str)
    failed = pyqtSignal(str)

    def run(self) -> None:
        try:
            req = urllib.request.Request(
                CATALOG_URL,
                headers={"User-Agent": "dvilOS-Store/1.0"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                raw = resp.read().decode("utf-8")
            data = json.loads(raw)
            if not isinstance(data, dict) or not isinstance(data.get("apps"), list):
                raise ValueError(tr("Invalid catalog.json format"))
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            CACHE_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            self.loaded.emit(data, tr("Catalog updated from GitHub"))
        except Exception as exc:
            self.failed.emit(str(exc))


def rank_nix_results(results: list[dict[str, str]], query: str) -> list[dict[str, str]]:
    q = query.strip().lower()

    def rank(item: dict[str, str]) -> tuple[int, int]:
        attr = item["attr"]
        a = attr.lower()
        n = item["name"].lower()
        nested = a.count(".")
        if attr == query:
            return (0, nested)
        if a == q:
            return (1, nested)
        if n == q:
            return (2, nested)
        if a.startswith(q):
            return (3, nested)
        if n.startswith(q):
            return (4, nested)
        if q in a or q in n:
            return (5, nested)
        return (6, 0)

    # Stable sorting preserves the backend's relevance order within each group.
    return sorted(results, key=rank)[:50]


def clean_nix_results(entries: Any, query: str) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    seen: set[str] = set()
    for attr, name, version, description in entries:
        if not isinstance(attr, str) or not ATTR_RE.fullmatch(attr) or attr in seen:
            continue
        seen.add(attr)
        results.append(
            {
                "attr": attr,
                "name": str(name or attr),
                "version": str(version or ""),
                "description": str(description or tr("No description")),
            }
        )
    return rank_nix_results(results, query)


def discover_nixos_search_config(deadline: float) -> dict[str, str]:
    """Refresh the public search configuration if the official frontend changes it."""
    def fetch(url: str) -> str:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError()
        req = urllib.request.Request(url, headers={"User-Agent": "dvilOS-Store/1.0"})
        with urllib.request.urlopen(req, timeout=remaining) as resp:
            return resp.read().decode("utf-8")

    html = fetch(NIXOS_SEARCH_SITE + "/")
    scripts = re.findall(r'<script[^>]+src="(/static/js/[^"]+[.]js)"', html)
    scripts.sort(key=lambda path: 0 if "/index." in path else 1)
    for path in scripts:
        script = fetch(NIXOS_SEARCH_SITE + path)
        version = re.search(r"elasticsearchMappingSchemaVersion\s*:\s*parseInt\(\s*['\"](\d+)", script)
        username = re.search(r"elasticsearchUsername\s*:\s*['\"]([^'\"]+)", script)
        password = re.search(r"elasticsearchPassword\s*:\s*['\"]([^'\"]+)", script)
        if version and username and password:
            config = {
                "version": version.group(1),
                "username": username.group(1),
                "password": password.group(1),
            }
            NIXOS_SEARCH_CONFIG.update(config)
            return config
    raise ValueError("NixOS Search configuration not found")


def fetch_online_nix_results(query: str) -> list[dict[str, str]]:
    deadline = time.monotonic() + NIXOS_SEARCH_TIMEOUT
    q = query.lower()
    escaped = "".join("\\" + ch if ch in ("\\", "*", "?") else ch for ch in q)
    payload = {
        "size": 100,
        "track_total_hits": False,
        "_source": ["package_attr_name", "package_pname", "package_pversion", "package_description"],
        "query": {
            "bool": {
                "filter": [{"term": {"type": "package"}}],
                "should": [
                    {"term": {"package_attr_name": {"value": query, "boost": 1000}}},
                    {"term": {"package_attr_name": {"value": q, "boost": 900}}},
                    {"term": {"package_pname": {"value": q, "boost": 500}}},
                    {"prefix": {"package_attr_name": {"value": q, "boost": 100, "case_insensitive": True}}},
                    {"wildcard": {"package_attr_name": {"value": f"*{escaped}*", "boost": 20, "case_insensitive": True}}},
                    {
                        "multi_match": {
                            "query": query,
                            "fields": [
                                "package_attr_name.edge^4",
                                "package_pname.edge^3",
                                "package_description^2",
                            ],
                            "operator": "and",
                        }
                    },
                ],
                "minimum_should_match": 1,
            }
        },
    }

    def request(config: dict[str, str]) -> Any:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError()
        token = base64.b64encode(f"{config['username']}:{config['password']}".encode()).decode("ascii")
        url = f"{NIXOS_SEARCH_SITE}/backend/latest-{config['version']}-nixos-unstable/_search"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Basic {token}",
                "User-Agent": "dvilOS-Store/1.0",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=remaining) as resp:
            return json.loads(resp.read().decode("utf-8"))

    try:
        data = request(dict(NIXOS_SEARCH_CONFIG))
    except urllib.error.HTTPError as exc:
        if exc.code not in (401, 403, 404):
            raise
        exc.close()
        data = request(discover_nixos_search_config(deadline))

    if not isinstance(data, dict) or data.get("timed_out") or data.get("_shards", {}).get("failed", 0):
        raise ValueError("Invalid NixOS Search response")
    hits = data["hits"]["hits"]
    entries = []
    for hit in hits:
        item = hit.get("_source") or {}
        entries.append(
            (
                item.get("package_attr_name"),
                item.get("package_pname"),
                item.get("package_pversion"),
                item.get("package_description"),
            )
        )
    return clean_nix_results(entries, query)


class NixSearchThread(QThread):
    finished_search = pyqtSignal(list, str, int)
    failed_search = pyqtSignal(str, int)
    fallback_search = pyqtSignal(int)

    def __init__(self, query: str, generation: int = 0) -> None:
        super().__init__()
        self.query = query.strip()
        self.generation = generation
        self.used_fallback = False
        self._cancelled = threading.Event()

    def cancel(self) -> None:
        self._cancelled.set()

    def _online(self) -> list[dict[str, str]]:
        done = threading.Event()
        outcome: dict[str, Any] = {}

        def fetch() -> None:
            try:
                outcome["results"] = fetch_online_nix_results(self.query)
            except Exception as exc:
                outcome["error"] = exc
            finally:
                done.set()

        # A daemon request lets cancellation and the overall deadline return immediately.
        threading.Thread(target=fetch, daemon=True).start()
        deadline = time.monotonic() + NIXOS_SEARCH_TIMEOUT
        while not done.wait(0.05):
            if self._cancelled.is_set():
                return []
            if time.monotonic() >= deadline:
                raise TimeoutError()
        if "error" in outcome:
            raise outcome["error"]
        return outcome["results"]

    @staticmethod
    def _stop_process(proc: subprocess.Popen) -> None:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            proc.communicate(timeout=0.5)
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()

    def _local(self) -> list[dict[str, str]]:
        env = os.environ.copy()
        env["NIXPKGS_ALLOW_UNFREE"] = "1"
        proc = subprocess.Popen(
            ["nix", "search", "--impure", "nixpkgs", self.query, "--json"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            start_new_session=True,
        )
        deadline = time.monotonic() + LOCAL_SEARCH_TIMEOUT
        try:
            while True:
                if self._cancelled.is_set():
                    self._stop_process(proc)
                    return []
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    self._stop_process(proc)
                    raise subprocess.TimeoutExpired(proc.args, LOCAL_SEARCH_TIMEOUT)
                try:
                    stdout, stderr = proc.communicate(timeout=min(0.1, remaining))
                    break
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if proc.poll() is None:
                self._stop_process(proc)

        if proc.returncode != 0:
            raise RuntimeError(stderr.strip() or tr("Could not complete the Nixpkgs search."))
        raw = json.loads(stdout or "{}")
        entries = []
        for full_key, info in raw.items():
            parts = full_key.split(".")
            if len(parts) >= 3 and parts[0] == "legacyPackages":
                attr = ".".join(parts[2:])
            else:
                attr = full_key
            if not isinstance(info, dict):
                continue
            entries.append((attr, info.get("pname"), info.get("version"), info.get("description")))
        return clean_nix_results(entries, self.query)

    def run(self) -> None:
        try:
            try:
                results = self._online()
            except Exception:
                if self._cancelled.is_set():
                    return
                self.used_fallback = True
                self.fallback_search.emit(self.generation)
                results = self._local()
            if not self._cancelled.is_set():
                self.finished_search.emit(results, self.query, self.generation)
        except subprocess.TimeoutExpired:
            if not self._cancelled.is_set():
                self.failed_search.emit(tr("The Nixpkgs search timed out."), self.generation)
        except Exception as exc:
            if not self._cancelled.is_set():
                self.failed_search.emit(str(exc), self.generation)


# Retain canceled workers until they finish; Qt must not destroy a running QThread.
_ACTIVE_SEARCH_THREADS: set[NixSearchThread] = set()


def _prune_search_threads() -> None:
    for thread in list(_ACTIVE_SEARCH_THREADS):
        if thread.isFinished() and thread.wait(0):
            _ACTIVE_SEARCH_THREADS.discard(thread)


class ApplyDialog(QDialog):
    succeeded = pyqtSignal()

    def __init__(self, plan: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Applying changes in dvilOS"))
        self.resize(680, 440)
        self.setModal(True)

        self._plan_file = tempfile.NamedTemporaryFile(
            mode="w",
            prefix="dvilos-store-plan-",
            suffix=".json",
            delete=False,
            encoding="utf-8",
        )
        plan = dict(plan)
        plan["locale"] = detect_locale()[0]
        json.dump(plan, self._plan_file, indent=2)
        self._plan_file.close()
        os.chmod(self._plan_file.name, 0o644)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        self.status_label = QLabel(tr("Requesting authorization and preparing nixos-rebuild…"))
        font = self.status_label.font()
        font.setBold(True)
        font.setPointSize(font.pointSize() + 1)
        self.status_label.setFont(font)
        layout.addWidget(self.status_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        layout.addWidget(self.progress)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        mono = QFont("monospace")
        mono.setStyleHint(QFont.StyleHint.Monospace)
        mono.setPointSize(9)
        self.log.setFont(mono)
        layout.addWidget(self.log, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        self.close_btn = QPushButton(tr("Close"))
        self.close_btn.setEnabled(False)
        self.close_btn.clicked.connect(self.accept)
        btn_row.addWidget(self.close_btn)
        layout.addLayout(btn_row)

        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._on_output)
        self.proc.finished.connect(self._on_finished)
        self.proc.errorOccurred.connect(self._on_error)

        self.proc.start(pkexec_bin(), [apply_helper_bin(), self._plan_file.name])

    def _on_output(self) -> None:
        text = bytes(self.proc.readAllStandardOutput()).decode("utf-8", errors="replace")
        if text:
            self.log.appendPlainText(text.rstrip("\n"))
            if "nixos-rebuild" in text:
                self.status_label.setText(tr("Rebuilding the system with nixos-rebuild…"))

    def _cleanup_plan(self) -> None:
        try:
            os.unlink(self._plan_file.name)
        except OSError:
            pass

    def _on_error(self, _err: QProcess.ProcessError) -> None:
        self._cleanup_plan()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.status_label.setText(tr("Could not start pkexec / dvilos-store-apply."))
        self.close_btn.setEnabled(True)

    def _on_finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        self._cleanup_plan()
        self.progress.setRange(0, 1)
        if exit_code == 0:
            self.progress.setValue(1)
            self.status_label.setText(tr("Changes applied successfully."))
            self.succeeded.emit()
        elif exit_code in (126, 127):
            self.progress.setValue(0)
            self.status_label.setText(tr("Authorization canceled by the user."))
        else:
            self.progress.setValue(0)
            self.status_label.setText(tr("Error applying changes (code {exit_code}). The previous configuration was restored.", exit_code=exit_code))
        self.close_btn.setEnabled(True)


class StoreWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(tr("dvilOS Store"))
        self.setWindowIcon(resolve_icon("system-software-install"))
        self.resize(980, 680)
        self.setMinimumSize(760, 520)

        self.live_mode = is_live_mode()
        self.catalog_apps: list[dict[str, Any]] = []
        self.catalog_categories: dict[str, Any] = {}
        self.active_modules: set[str] = set()
        self.extra_packages: set[str] = set()
        self.selected_category: str | None = None
        self.nixpkgs_results: list[dict[str, str]] = []

        self.pending_add_modules: set[str] = set()
        self.pending_remove_modules: set[str] = set()
        self.pending_add_packages: set[str] = set()
        self.pending_remove_packages: set[str] = set()

        self.fetch_thread: CatalogFetchThread | None = None
        self.search_thread: NixSearchThread | None = None
        self.search_generation = 0
        self.active_trials: dict[str, QProcess] = {}
        self._closing = False

        self._build_ui()
        self._apply_styles()
        self._load_initial_catalog()
        self._reload_installed()
        self._render_all()
        self.refresh_catalog(silent=True)

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        main = QVBoxLayout(root)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)

        header = QFrame()
        header.setObjectName("headerBar")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(20, 14, 20, 14)
        hl.setSpacing(12)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(resolve_icon("system-software-install").pixmap(QSize(28, 28)))
        hl.addWidget(icon_lbl)

        title = QLabel("dvilOS Store")
        title.setObjectName("appTitle")
        hl.addWidget(title)

        hl.addSpacing(8)

        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        seg = QFrame()
        seg.setObjectName("segmentedControl")
        segl = QHBoxLayout(seg)
        segl.setContentsMargins(3, 3, 3, 3)
        segl.setSpacing(2)

        self.btn_tab_catalog = QPushButton(tr("Catalog"))
        self.btn_tab_installed = QPushButton(tr("Installed apps"))
        self.btn_tab_nixpkgs = QPushButton(tr("Nixpkgs (Advanced)"))
        for idx, btn in enumerate((self.btn_tab_catalog, self.btn_tab_installed, self.btn_tab_nixpkgs)):
            btn.setCheckable(True)
            btn.setObjectName("segBtn")
            self.tab_group.addButton(btn, idx)
            segl.addWidget(btn)
        self.btn_tab_catalog.setChecked(True)
        self.tab_group.idClicked.connect(self._on_tab_changed)
        hl.addWidget(seg)

        hl.addStretch(1)

        self.search_input = QLineEdit()
        self.search_input.setObjectName("searchBox")
        self.search_input.setPlaceholderText(tr("Filter applications…"))
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setFixedWidth(230)
        self.search_input.textChanged.connect(self._render_current_catalog_views)
        hl.addWidget(self.search_input)

        self.refresh_btn = QPushButton(tr("Refresh"))
        self.refresh_btn.setObjectName("secondaryBtn")
        self.refresh_btn.clicked.connect(lambda: self.refresh_catalog(silent=False))
        hl.addWidget(self.refresh_btn)

        main.addWidget(header)

        if self.live_mode:
            banner = QFrame()
            banner.setObjectName("liveBanner")
            bl = QHBoxLayout(banner)
            bl.setContentsMargins(20, 10, 20, 10)
            lbl = QLabel(
                tr("Live Mode: changes exist only in RAM and are lost on restart. You can use Try to test apps; install dvilOS to install them permanently.")
            )
            lbl.setWordWrap(True)
            bl.addWidget(lbl)
            main.addWidget(banner)

        self.stack = QStackedWidget()
        main.addWidget(self.stack, 1)

        p0 = QWidget()
        p0l = QVBoxLayout(p0)
        p0l.setContentsMargins(20, 14, 20, 14)
        p0l.setSpacing(12)

        self.cat_bar_widget = QWidget()
        self.cat_bar_layout = QHBoxLayout(self.cat_bar_widget)
        self.cat_bar_layout.setContentsMargins(0, 0, 0, 0)
        self.cat_bar_layout.setSpacing(8)
        p0l.addWidget(self.cat_bar_widget)

        self.catalog_scroll = QScrollArea()
        self.catalog_scroll.setWidgetResizable(True)
        self.catalog_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.catalog_container = QWidget()
        self.catalog_list_layout = QVBoxLayout(self.catalog_container)
        self.catalog_list_layout.setContentsMargins(0, 0, 6, 0)
        self.catalog_list_layout.setSpacing(10)
        self.catalog_scroll.setWidget(self.catalog_container)
        p0l.addWidget(self.catalog_scroll, 1)
        self.stack.addWidget(p0)

        p1 = QWidget()
        p1l = QVBoxLayout(p1)
        p1l.setContentsMargins(20, 14, 20, 14)
        p1l.setSpacing(10)

        self.installed_scroll = QScrollArea()
        self.installed_scroll.setWidgetResizable(True)
        self.installed_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.installed_container = QWidget()
        self.installed_list_layout = QVBoxLayout(self.installed_container)
        self.installed_list_layout.setContentsMargins(0, 0, 6, 0)
        self.installed_list_layout.setSpacing(10)
        self.installed_scroll.setWidget(self.installed_container)
        p1l.addWidget(self.installed_scroll, 1)
        self.stack.addWidget(p1)

        p2 = QWidget()
        p2l = QVBoxLayout(p2)
        p2l.setContentsMargins(20, 14, 20, 14)
        p2l.setSpacing(12)

        nix_top = QHBoxLayout()
        nix_top.setSpacing(8)
        self.nix_query_input = QLineEdit()
        self.nix_query_input.setObjectName("searchBox")
        self.nix_query_input.setPlaceholderText(tr("Search for a Nixpkgs package (e.g. obsidian, gimp, audacity, blender)…"))
        self.nix_query_input.returnPressed.connect(self._start_nix_search)
        nix_top.addWidget(self.nix_query_input, 1)

        self.nix_search_btn = QPushButton(tr("Search"))
        self.nix_search_btn.setObjectName("primaryBtn")
        self.nix_search_btn.clicked.connect(self._start_nix_search)
        nix_top.addWidget(self.nix_search_btn)
        p2l.addLayout(nix_top)

        self.nix_status_lbl = QLabel(
            tr("Search for any Nixpkgs package to try it immediately or add it to extraPackages.")
        )
        self.nix_status_lbl.setObjectName("mutedText")
        self.nix_status_lbl.setWordWrap(True)
        self.nix_status_lbl.setTextFormat(Qt.TextFormat.PlainText)
        p2l.addWidget(self.nix_status_lbl)

        self.nix_progress = QProgressBar()
        self.nix_progress.setRange(0, 0)
        self.nix_progress.setTextVisible(False)
        self.nix_progress.setFixedHeight(6)
        self.nix_progress.hide()
        p2l.addWidget(self.nix_progress)

        self.nix_scroll = QScrollArea()
        self.nix_scroll.setWidgetResizable(True)
        self.nix_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.nix_container = QWidget()
        self.nix_list_layout = QVBoxLayout(self.nix_container)
        self.nix_list_layout.setContentsMargins(0, 0, 6, 0)
        self.nix_list_layout.setSpacing(10)
        self.nix_scroll.setWidget(self.nix_container)
        p2l.addWidget(self.nix_scroll, 1)
        self.stack.addWidget(p2)

        self.batch_bar = QFrame()
        self.batch_bar.setObjectName("batchBar")
        bbl = QHBoxLayout(self.batch_bar)
        bbl.setContentsMargins(20, 12, 20, 12)
        bbl.setSpacing(12)

        self.batch_summary_lbl = QLabel("")
        self.batch_summary_lbl.setObjectName("batchSummary")
        bbl.addWidget(self.batch_summary_lbl)
        bbl.addStretch(1)

        self.discard_btn = QPushButton(tr("Discard"))
        self.discard_btn.setObjectName("secondaryBtn")
        self.discard_btn.clicked.connect(self._discard_pending)
        bbl.addWidget(self.discard_btn)

        self.apply_btn = QPushButton(tr("Apply changes"))
        self.apply_btn.setObjectName("primaryBtn")
        self.apply_btn.clicked.connect(self._apply_changes)
        bbl.addWidget(self.apply_btn)

        self.batch_bar.setVisible(False)
        main.addWidget(self.batch_bar)

        footer = QFrame()
        footer.setObjectName("footerBar")
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(20, 6, 20, 6)
        self.footer_lbl = QLabel(tr("Ready"))
        self.footer_lbl.setObjectName("mutedText")
        fl.addWidget(self.footer_lbl)
        self.trial_progress = QProgressBar()
        self.trial_progress.setRange(0, 0)
        self.trial_progress.setTextVisible(False)
        self.trial_progress.setFixedWidth(120)
        self.trial_progress.setFixedHeight(12)
        self.trial_progress.hide()
        fl.addWidget(self.trial_progress)
        fl.addStretch(1)
        main.addWidget(footer)

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            """
            #headerBar {
                border-bottom: 1px solid palette(mid);
            }
            #appTitle {
                font-size: 16px;
                font-weight: 700;
            }
            #segmentedControl {
                border: 1px solid palette(mid);
                border-radius: 8px;
                background: palette(base);
            }
            #segBtn {
                border: none;
                border-radius: 6px;
                padding: 5px 12px;
                font-weight: 500;
            }
            #segBtn:checked {
                background: #007AFF;
                color: white;
            }
            #searchBox {
                border: 1px solid palette(mid);
                border-radius: 8px;
                padding: 6px 10px;
                background: palette(base);
            }
            #liveBanner {
                background: rgba(255, 149, 0, 0.14);
                border-bottom: 1px solid rgba(255, 149, 0, 0.4);
            }
            #catPill {
                border: 1px solid palette(mid);
                border-radius: 14px;
                padding: 4px 12px;
                background: palette(base);
            }
            #catPill:checked {
                background: #007AFF;
                color: white;
                border-color: #007AFF;
            }
            #appCard {
                border: 1px solid palette(mid);
                border-radius: 10px;
                background: palette(base);
            }
            #appName {
                font-size: 14px;
                font-weight: 600;
            }
            #mutedText {
                color: palette(placeholder-text);
                font-size: 12px;
            }
            #catTag {
                font-size: 11px;
                padding: 2px 8px;
                border-radius: 8px;
                background: palette(alternate-base);
                border: 1px solid palette(mid);
            }
            #badgeInstalled {
                font-size: 11px;
                font-weight: 600;
                padding: 2px 8px;
                border-radius: 8px;
                background: rgba(52, 199, 89, 0.18);
                color: #1f8b3d;
            }
            #badgePendingAdd {
                font-size: 11px;
                font-weight: 600;
                padding: 2px 8px;
                border-radius: 8px;
                background: rgba(255, 149, 0, 0.2);
                color: #b86200;
            }
            #badgePendingRemove {
                font-size: 11px;
                font-weight: 600;
                padding: 2px 8px;
                border-radius: 8px;
                background: rgba(255, 59, 48, 0.18);
                color: #c62828;
            }
            #primaryBtn {
                background: #007AFF;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 6px 14px;
                font-weight: 600;
            }
            #primaryBtn:hover {
                background: #0066d6;
            }
            #primaryBtn:disabled {
                background: palette(mid);
                color: palette(button-text);
            }
            #dangerBtn {
                background: rgba(255, 59, 48, 0.14);
                color: #c62828;
                border: 1px solid rgba(255, 59, 48, 0.35);
                border-radius: 7px;
                padding: 6px 12px;
                font-weight: 600;
            }
            #dangerBtn:hover {
                background: rgba(255, 59, 48, 0.24);
            }
            #secondaryBtn {
                border: 1px solid palette(mid);
                border-radius: 7px;
                padding: 6px 12px;
                background: palette(button);
            }
            #batchBar {
                border-top: 1px solid palette(mid);
                background: palette(alternate-base);
            }
            #batchSummary {
                font-weight: 600;
                font-size: 13px;
            }
            #footerBar {
                border-top: 1px solid palette(mid);
            }
            """
        )

    def _on_tab_changed(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)
        self.search_input.setVisible(idx in (0, 1))

    def _load_initial_catalog(self) -> None:
        paths = [CACHE_FILE, fallback_catalog_path()]
        # Prefer the bundled multilingual catalog over a cache from an older schema.
        try:
            cached = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            bundled = json.loads(fallback_catalog_path().read_text(encoding="utf-8"))
            if (
                isinstance(cached, dict)
                and isinstance(bundled, dict)
                and isinstance(bundled.get("apps"), list)
                and isinstance(cached.get("version", 1), int)
                and isinstance(bundled.get("version", 1), int)
                and cached.get("version", 1) < bundled.get("version", 1)
            ):
                paths.reverse()
        except (OSError, ValueError):
            pass
        for path in paths:
            if path.exists():
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    if isinstance(data, dict) and isinstance(data.get("apps"), list):
                        self._set_catalog(data)
                        self.footer_lbl.setText(tr("Local catalog loaded ({count} applications)", count=len(self.catalog_apps)))
                        return
                except Exception:
                    continue
        self.catalog_apps = []

    def _set_catalog(self, data: dict[str, Any]) -> None:
        self.catalog_apps = data.get("apps", [])
        categories = data.get("categories")
        self.catalog_categories = categories if isinstance(categories, dict) else {}

    def _category_id(self, app: dict[str, Any]) -> str:
        return str(app.get("category") or "")

    def _category_label(self, category: str) -> str:
        if not category:
            return tr("Other")
        if category in self.catalog_categories:
            return resolve_text(self.catalog_categories[category], detect_locale()) or category
        return category

    def _reload_installed(self) -> None:
        self.active_modules, self.extra_packages = load_installed_state()

    def refresh_catalog(self, silent: bool = False) -> None:
        if self.fetch_thread and self.fetch_thread.isRunning():
            return
        self.refresh_btn.setEnabled(False)
        if not silent:
            self.footer_lbl.setText(tr("Updating catalog from GitHub…"))
        self.fetch_thread = CatalogFetchThread()
        self.fetch_thread.loaded.connect(self._on_catalog_loaded)
        self.fetch_thread.failed.connect(lambda err: self._on_catalog_failed(err, silent))
        self.fetch_thread.start()

    def _on_catalog_loaded(self, data: dict[str, Any], msg: str) -> None:
        self.refresh_btn.setEnabled(True)
        self._set_catalog(data)
        self.footer_lbl.setText(tr("{msg} ({count} applications)", msg=msg, count=len(self.catalog_apps)))
        self._render_all()

    def _on_catalog_failed(self, err: str, silent: bool) -> None:
        self.refresh_btn.setEnabled(True)
        if silent:
            self.footer_lbl.setText(tr("Cannot connect to GitHub; using local catalog ({count} applications)", count=len(self.catalog_apps)))
        else:
            self.footer_lbl.setText(tr("Could not update the catalog ({err}); using local copy.", err=err))

    def _is_catalog_app_installed(self, app: dict[str, Any]) -> bool:
        mod = app.get("moduleId")
        attr = app.get("attr")
        return (bool(mod) and mod in self.active_modules) or (bool(attr) and attr in self.extra_packages)

    def _catalog_app_pending_state(self, app: dict[str, Any]) -> str | None:
        mod = app.get("moduleId")
        attr = app.get("attr")
        app_type = app.get("type", "nixpkgs")
        if app_type == "module" and mod:
            if mod in self.pending_add_modules:
                return "add"
            if mod in self.pending_remove_modules:
                return "remove"
        else:
            if attr and attr in self.pending_add_packages:
                return "add"
            if (mod and mod in self.pending_remove_modules) or (attr and attr in self.pending_remove_packages):
                return "remove"
        return None

    def _toggle_catalog_app(self, app: dict[str, Any]) -> None:
        if self.live_mode:
            return
        installed = self._is_catalog_app_installed(app)
        pending = self._catalog_app_pending_state(app)
        mod = app.get("moduleId")
        attr = app.get("attr")
        app_type = app.get("type", "nixpkgs")

        if pending == "add":
            if app_type == "module" and mod:
                self.pending_add_modules.discard(mod)
            elif attr:
                self.pending_add_packages.discard(attr)
        elif pending == "remove":
            if mod:
                self.pending_remove_modules.discard(mod)
            if attr:
                self.pending_remove_packages.discard(attr)
        elif installed:
            if mod and mod in self.active_modules:
                self.pending_remove_modules.add(mod)
            if attr and attr in self.extra_packages:
                self.pending_remove_packages.add(attr)
        else:
            if app_type == "module" and mod:
                self.pending_add_modules.add(mod)
            elif attr:
                self.pending_add_packages.add(attr)

        self._update_batch_bar()
        self._render_all()

    def _toggle_nixpkgs_attr(self, attr: str) -> None:
        if self.live_mode:
            return
        installed = attr in self.extra_packages
        if attr in self.pending_add_packages:
            self.pending_add_packages.discard(attr)
        elif attr in self.pending_remove_packages:
            self.pending_remove_packages.discard(attr)
        elif installed:
            self.pending_remove_packages.add(attr)
        else:
            self.pending_add_packages.add(attr)

        self._update_batch_bar()
        self._render_all()

    def _update_trial_progress(self) -> None:
        self.trial_progress.setVisible(bool(self.active_trials))

    def _try_package(self, attr: str, label: str) -> None:
        if not attr or not ATTR_RE.match(attr):
            return
        if attr in self.active_trials or self._closing:
            return
        self.footer_lbl.setText(tr("Downloading and opening {label} (nix run nixpkgs#{attr})…", label=label, attr=attr))
        proc = QProcess(self)
        env = proc.processEnvironment()
        for k, v in os.environ.items():
            env.insert(k, v)
        env.insert("NIXPKGS_ALLOW_UNFREE", "1")
        proc.setProcessEnvironment(env)
        proc.finished.connect(lambda code, _st, p=proc, a=attr, name=label: self._on_try_finished(p, a, name, code))
        proc.errorOccurred.connect(lambda err, p=proc, a=attr, name=label: self._on_try_error(p, a, name, err))
        self.active_trials[attr] = proc
        self._update_trial_progress()
        self._render_all()
        try:
            proc.start("nix", ["run", "--impure", f"nixpkgs#{attr}"])
        except Exception as exc:
            self._finish_trial(proc, attr, tr("Could not start trial of {label} ({err}).", label=label, err=str(exc)))

    def _finish_trial(self, proc: QProcess, attr: str, message: str) -> None:
        if self.active_trials.get(attr) is not proc:
            return
        self.active_trials.pop(attr, None)
        proc.deleteLater()
        if self._closing:
            return
        self.footer_lbl.setText(message)
        self._update_trial_progress()
        self._render_all()

    def _on_try_finished(self, proc: QProcess, attr: str, label: str, code: int) -> None:
        if self.active_trials.get(attr) is not proc:
            return
        if code == 0:
            message = tr("Trial of {label} closed.", label=label)
        else:
            err = bytes(proc.readAllStandardError()).decode("utf-8", errors="replace").strip().splitlines()
            tail = err[-1] if err else tr("code {code}", code=code)
            message = tr("Trial of {label} finished ({tail}).", label=label, tail=tail)
        self._finish_trial(proc, attr, message)

    def _on_try_error(self, proc: QProcess, attr: str, label: str, error: QProcess.ProcessError) -> None:
        if self.active_trials.get(attr) is not proc:
            return
        # Crashes are followed by finished(); read, write and timeout errors do not
        # necessarily mean the process has stopped.
        if error == QProcess.ProcessError.FailedToStart:
            self._finish_trial(
                proc,
                attr,
                tr("Could not start trial of {label} ({err}).", label=label, err=proc.errorString()),
            )

    def _clear_layout(self, layout: QVBoxLayout | QHBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.deleteLater()

    def _render_categories(self) -> None:
        self._clear_layout(self.cat_bar_layout)
        cats: list[str | None] = [None]
        for app in self.catalog_apps:
            c = self._category_id(app)
            if c not in cats:
                cats.append(c)
        if self.selected_category not in cats:
            self.selected_category = None

        for c in cats:
            label = tr("All") if c is None else self._category_label(c)
            btn = QPushButton(label.replace("&", "&&"))
            btn.setObjectName("catPill")
            btn.setCheckable(True)
            btn.setChecked(c == self.selected_category)
            btn.clicked.connect(lambda _chk, cat=c: self._select_category(cat))
            self.cat_bar_layout.addWidget(btn)
        self.cat_bar_layout.addStretch(1)

    def _select_category(self, category: str | None) -> None:
        self.selected_category = category
        self._render_categories()
        self._render_catalog_list()

    def _make_card(
        self,
        *,
        name: str,
        description: str,
        icon_name: str | None,
        category: str | None,
        installed: bool,
        pending: str | None,
        try_attr: str | None,
        on_toggle,
    ) -> QFrame:
        card = QFrame()
        card.setObjectName("appCard")
        hl = QHBoxLayout(card)
        hl.setContentsMargins(14, 12, 14, 12)
        hl.setSpacing(14)

        ico = QLabel()
        ico.setPixmap(resolve_icon(icon_name).pixmap(QSize(38, 38)))
        ico.setFixedSize(40, 40)
        ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hl.addWidget(ico)

        mid = QVBoxLayout()
        mid.setSpacing(4)
        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        name_lbl = QLabel(name)
        name_lbl.setObjectName("appName")
        top_row.addWidget(name_lbl)

        if category:
            cat_lbl = QLabel(category)
            cat_lbl.setObjectName("catTag")
            top_row.addWidget(cat_lbl)

        if pending == "add":
            b = QLabel(tr("Pending installation"))
            b.setObjectName("badgePendingAdd")
            top_row.addWidget(b)
        elif pending == "remove":
            b = QLabel(tr("Pending removal"))
            b.setObjectName("badgePendingRemove")
            top_row.addWidget(b)
        elif installed:
            b = QLabel(tr("Installed"))
            b.setObjectName("badgeInstalled")
            top_row.addWidget(b)

        top_row.addStretch(1)
        mid.addLayout(top_row)

        desc_lbl = QLabel(description)
        desc_lbl.setObjectName("mutedText")
        desc_lbl.setWordWrap(True)
        mid.addWidget(desc_lbl)
        hl.addLayout(mid, 1)

        actions = QHBoxLayout()
        actions.setSpacing(8)

        if try_attr and not installed:
            try_btn = QPushButton(tr("Try"))
            try_btn.setObjectName("secondaryBtn")
            try_btn.setToolTip(tr("Try without installing (nix run nixpkgs#{try_attr})", try_attr=try_attr))
            if try_attr in self.active_trials:
                try_btn.setText(tr("Opening…"))
                try_btn.setEnabled(False)
                try_btn.setToolTip(tr("Downloading or running {name}…", name=name))
            else:
                try_btn.setEnabled(True)
            try_btn.clicked.connect(lambda _=False, a=try_attr, n=name: self._try_package(a, n))
            actions.addWidget(try_btn)

        if pending is not None:
            act_btn = QPushButton(tr("Cancel"))
            act_btn.setObjectName("secondaryBtn")
        elif installed:
            act_btn = QPushButton(tr("Remove"))
            act_btn.setObjectName("dangerBtn")
        else:
            act_btn = QPushButton(tr("Install"))
            act_btn.setObjectName("primaryBtn")

        if self.live_mode:
            act_btn.setEnabled(False)
            act_btn.setToolTip(tr("Not available in Live Mode. Install dvilOS to install applications."))
        act_btn.clicked.connect(on_toggle)
        actions.addWidget(act_btn)

        hl.addLayout(actions)
        return card

    def _render_catalog_list(self) -> None:
        self._clear_layout(self.catalog_list_layout)
        q = self.search_input.text().strip().lower()
        shown = 0
        for app in self.catalog_apps:
            cat = self._category_id(app)
            if self.selected_category is not None and cat != self.selected_category:
                continue
            name = resolve_text(app.get("name", app.get("id", "")), detect_locale())
            description = resolve_text(app.get("description", ""), detect_locale())
            category_label = self._category_label(cat)
            haystack = f"{name} {description} {category_label} {cat} {app.get('id', '')}".lower()
            if q and q not in haystack:
                continue
            card = self._make_card(
                name=name,
                description=description,
                icon_name=app.get("icon"),
                category=category_label,
                installed=self._is_catalog_app_installed(app),
                pending=self._catalog_app_pending_state(app),
                try_attr=app.get("tryAttr"),
                on_toggle=lambda _=False, a=app: self._toggle_catalog_app(a),
            )
            self.catalog_list_layout.addWidget(card)
            shown += 1

        if shown == 0:
            empty = QLabel(tr("No applications found matching this filter."))
            empty.setObjectName("mutedText")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.catalog_list_layout.addWidget(empty)
        self.catalog_list_layout.addStretch(1)

    def _render_installed_list(self) -> None:
        self._clear_layout(self.installed_list_layout)
        q = self.search_input.text().strip().lower()
        shown = 0
        catalog_attrs: set[str] = set()

        for app in self.catalog_apps:
            if app.get("attr"):
                catalog_attrs.add(str(app["attr"]))
            if not self._is_catalog_app_installed(app):
                continue
            name = resolve_text(app.get("name", app.get("id", "")), detect_locale())
            description = resolve_text(app.get("description", ""), detect_locale())
            cat = self._category_id(app)
            category_label = self._category_label(cat) if cat else ""
            haystack = f"{name} {description} {category_label} {app.get('id', '')}".lower()
            if q and q not in haystack:
                continue
            card = self._make_card(
                name=name,
                description=description,
                icon_name=app.get("icon"),
                category=category_label,
                installed=True,
                pending=self._catalog_app_pending_state(app),
                try_attr=app.get("tryAttr"),
                on_toggle=lambda _=False, a=app: self._toggle_catalog_app(a),
            )
            self.installed_list_layout.addWidget(card)
            shown += 1

        for attr in sorted(self.extra_packages - catalog_attrs):
            if q and q not in attr.lower():
                continue
            pending = "remove" if attr in self.pending_remove_packages else None
            card = self._make_card(
                name=attr,
                description=tr("Additional Nixpkgs package installed in extraPackages."),
                icon_name="package-x-generic",
                category="Nixpkgs",
                installed=True,
                pending=pending,
                try_attr=attr,
                on_toggle=lambda _=False, a=attr: self._toggle_nixpkgs_attr(a),
            )
            self.installed_list_layout.addWidget(card)
            shown += 1

        if shown == 0:
            empty = QLabel(tr("No additional applications installed yet."))
            empty.setObjectName("mutedText")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.installed_list_layout.addWidget(empty)
        self.installed_list_layout.addStretch(1)

    def _render_nixpkgs_list(self) -> None:
        self._clear_layout(self.nix_list_layout)
        for item in self.nixpkgs_results:
            attr = item["attr"]
            ver = f" ({item['version']})" if item["version"] else ""
            installed = attr in self.extra_packages
            pending = (
                "add"
                if attr in self.pending_add_packages
                else "remove"
                if attr in self.pending_remove_packages
                else None
            )
            card = self._make_card(
                name=f"{attr}{ver}",
                description=item["description"],
                icon_name="package-x-generic",
                category="Nixpkgs",
                installed=installed,
                pending=pending,
                try_attr=attr,
                on_toggle=lambda _=False, a=attr: self._toggle_nixpkgs_attr(a),
            )
            self.nix_list_layout.addWidget(card)
        self.nix_list_layout.addStretch(1)

    def _render_current_catalog_views(self) -> None:
        self._render_catalog_list()
        self._render_installed_list()

    def _render_all(self) -> None:
        self._render_categories()
        self._render_catalog_list()
        self._render_installed_list()
        self._render_nixpkgs_list()

    def _cancel_nix_search(self) -> None:
        if self.search_thread is not None:
            self.search_thread.cancel()
            self.search_thread = None
        _prune_search_threads()

    def _start_nix_search(self) -> None:
        query = self.nix_query_input.text().strip()
        self.search_generation += 1
        generation = self.search_generation
        self._cancel_nix_search()

        self.nixpkgs_results = []
        self._clear_layout(self.nix_list_layout)
        self.nix_scroll.verticalScrollBar().setValue(0)
        self.nix_query_input.setEnabled(True)
        self.nix_search_btn.setEnabled(True)

        if not query:
            self.nix_progress.hide()
            self.nix_status_lbl.setText(
                tr("Search for any Nixpkgs package to try it immediately or add it to extraPackages.")
            )
            return

        self.nix_status_lbl.setText(tr('Searching Nixpkgs for "{query}"…', query=query))
        self.nix_progress.show()
        thread = NixSearchThread(query, generation)
        self.search_thread = thread
        _ACTIVE_SEARCH_THREADS.add(thread)
        thread.finished_search.connect(self._on_nix_search_done)
        thread.failed_search.connect(self._on_nix_search_failed)
        thread.fallback_search.connect(self._on_nix_search_fallback)
        thread.start()

    def _on_nix_search_fallback(self, generation: int) -> None:
        if generation != self.search_generation:
            return
        self.nix_status_lbl.setText(
            tr("Online search is unavailable. Searching local Nixpkgs; this may take a few minutes…")
        )

    def _on_nix_search_done(self, results: list[dict[str, str]], query: str, generation: int) -> None:
        if generation != self.search_generation:
            return
        self.nix_search_btn.setEnabled(True)
        self.nix_progress.hide()
        self.nixpkgs_results = results
        if results:
            status = tr('{count} results for "{query}" in Nixpkgs.', count=len(results), query=query)
        else:
            status = tr('No packages found for "{query}".', query=query)
        if self.search_thread is not None and self.search_thread.used_fallback:
            status += " " + tr("Results from local Nixpkgs (online search unavailable).")
        self.nix_status_lbl.setText(status)
        self._render_nixpkgs_list()

    def _on_nix_search_failed(self, err: str, generation: int) -> None:
        if generation != self.search_generation:
            return
        self.nix_search_btn.setEnabled(True)
        self.nix_progress.hide()
        self.nixpkgs_results = []
        self._render_nixpkgs_list()
        self.nix_status_lbl.setText(tr("Error searching Nixpkgs: {err}", err=err))

    def closeEvent(self, event) -> None:
        self.search_generation += 1
        self._cancel_nix_search()
        deadline = time.monotonic() + 1.5
        for thread in list(_ACTIVE_SEARCH_THREADS):
            thread.cancel()
            thread.wait(max(0, int((deadline - time.monotonic()) * 1000)))
        _prune_search_threads()
        self._closing = True
        trials = list(self.active_trials.values())
        self.active_trials.clear()
        for proc in trials:
            try:
                proc.blockSignals(True)
                if proc.state() != QProcess.ProcessState.NotRunning:
                    proc.terminate()
            except RuntimeError:
                pass
        deadline = time.monotonic() + 1.0
        for proc in trials:
            try:
                if proc.state() != QProcess.ProcessState.NotRunning:
                    remaining = max(0, int((deadline - time.monotonic()) * 1000))
                    if not proc.waitForFinished(remaining):
                        proc.kill()
                        proc.waitForFinished(500)
                proc.deleteLater()
            except RuntimeError:
                pass
        self._update_trial_progress()
        super().closeEvent(event)

    def _update_batch_bar(self) -> None:
        add_count = len(self.pending_add_modules) + len(self.pending_add_packages)
        rem_count = len(self.pending_remove_modules) + len(self.pending_remove_packages)
        if add_count == 0 and rem_count == 0:
            self.batch_bar.setVisible(False)
            return
        parts: list[str] = []
        if add_count:
            parts.append(tr("{add_count} to install", add_count=add_count))
        if rem_count:
            parts.append(tr("{rem_count} to remove", rem_count=rem_count))
        self.batch_summary_lbl.setText(", ".join(parts))
        self.apply_btn.setEnabled(not self.live_mode)
        self.batch_bar.setVisible(True)

    def _discard_pending(self) -> None:
        self.pending_add_modules.clear()
        self.pending_remove_modules.clear()
        self.pending_add_packages.clear()
        self.pending_remove_packages.clear()
        self._update_batch_bar()
        self._render_all()

    def _apply_changes(self) -> None:
        if self.live_mode:
            return
        plan = {
            "addModules": sorted(self.pending_add_modules),
            "removeModules": sorted(self.pending_remove_modules),
            "addPackages": sorted(self.pending_add_packages),
            "removePackages": sorted(self.pending_remove_packages),
        }
        dlg = ApplyDialog(plan, self)
        dlg.succeeded.connect(self._on_apply_succeeded)
        dlg.exec()

    def _on_apply_succeeded(self) -> None:
        self.pending_add_modules.clear()
        self.pending_remove_modules.clear()
        self.pending_add_packages.clear()
        self.pending_remove_packages.clear()
        self._reload_installed()
        self._update_batch_bar()
        self._render_all()
        self.footer_lbl.setText(tr("System updated successfully."))


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("dvilOS Store")
    app.setDesktopFileName("org.dvilos.store")
    win = StoreWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
