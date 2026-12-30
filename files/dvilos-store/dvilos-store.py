#!/usr/bin/env python3
"""dvilOS Store — Minimal native Qt6 application store for dvilOS."""

from __future__ import annotations

import base64
import codecs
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

from PyQt6.QtCore import QEvent, QLocale, QProcess, QRect, QSize, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QIcon, QPalette
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from dvilos_store_pins import (
    PINS_PATH,
    UPDATES_CACHE_FILE,
    attr_for_app_key,
    effective_pin_for,
    eval_versions_for_pin,
    fetch_latest_unstable_rev,
    is_valid_pin,
    load_apps_pins,
    now_iso,
    prefetch_nixpkgs_rev,
    read_base_nixpkgs_pin,
    validate_pins_data,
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
    "No internet connection": {"en": "No internet connection", "es": "Sin conexión a internet"},
    "Could not connect. Check your network connection and try again.": {"en": "Could not connect. Check your network connection and try again.", "es": "No se pudo conectar. Comprueba tu conexión de red e inténtalo de nuevo."},
    "Installed apps": {"en": "Installed", "es": "Instaladas"},
    "Invalid catalog.json format": {"en": "Invalid catalog.json format", "es": "Formato de catalog.json no válido"},
    "Catalog updated from GitHub": {"en": "Catalog updated from GitHub", "es": "Catálogo actualizado desde GitHub"},
    "Could not complete the Nixpkgs search.": {"en": "Could not complete the Nixpkgs search.", "es": "No se pudo completar la búsqueda en Nixpkgs."},
    "No description": {"en": "No description", "es": "Sin descripción"},
    "The Nixpkgs search timed out.": {"en": "The Nixpkgs search timed out.", "es": "La búsqueda en Nixpkgs ha superado el tiempo de espera."},
    "Close": {"en": "Close", "es": "Cerrar"},
    "Could not start pkexec / dvilos-store-apply.": {"en": "Could not start pkexec / dvilos-store-apply.", "es": "No se pudo iniciar pkexec / dvilos-store-apply."},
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
    "Ready": {"en": "Ready", "es": "Listo"},
    "Local catalog loaded ({count} applications)": {"en": "Local catalog loaded ({count} applications)", "es": "Catálogo local cargado ({count} aplicaciones)"},
    "Updating catalog from GitHub…": {"en": "Updating catalog from GitHub…", "es": "Actualizando catálogo desde GitHub…"},
    "{msg} ({count} applications)": {"en": "{msg} ({count} applications)", "es": "{msg} ({count} aplicaciones)"},
    "Cannot connect to GitHub; using local catalog ({count} applications)": {"en": "Cannot connect to GitHub; using local catalog ({count} applications)", "es": "Sin conexión a GitHub; usando catálogo local ({count} aplicaciones)"},
    "Could not update the catalog ({err}); using local copy.": {"en": "Could not update the catalog ({err}); using local copy.", "es": "No se pudo actualizar el catálogo ({err}); usando copia local."},
    "Downloading and opening {label} (nix run nixpkgs#{attr})…": {"en": "Downloading and opening {label} (nix run nixpkgs#{attr})…", "es": "Descargando y abriendo {label} (nix run nixpkgs#{attr})…"},
    "Opening…": {"en": "Opening…", "es": "Abriendo…"},
    "Downloading or running {name}…": {"en": "Downloading or running {name}…", "es": "Descargando o ejecutando {name}…"},
    "Close the active trial before installing.": {"en": "Close the active trial before installing.", "es": "Cierra la prueba activa antes de instalar."},
    "Could not start trial of {label} ({err}).": {"en": "Could not start trial of {label} ({err}).", "es": "No se pudo iniciar la prueba de {label} ({err})."},
    "Trial of {label} closed.": {"en": "Trial of {label} closed.", "es": "Prueba de {label} cerrada."},
    "code {code}": {"en": "code {code}", "es": "código {code}"},
    "Trial of {label} finished ({tail}).": {"en": "Trial of {label} finished ({tail}).", "es": "Prueba de {label} finalizada ({tail})."},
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
    "All": {"en": "All", "es": "Todas"},
    "Other": {"en": "Other", "es": "Otras"},
    "dvilOS Store": {"en": "dvilOS Store", "es": "dvilOS Store"},
    "Online search is unavailable. Searching local Nixpkgs; this may take a few minutes…": {"en": "Online search is unavailable. Searching local Nixpkgs; this may take a few minutes…", "es": "La búsqueda en línea no está disponible. Buscando en Nixpkgs local; puede tardar unos minutos…"},
    "Results from local Nixpkgs (online search unavailable).": {"en": "Results from local Nixpkgs (online search unavailable).", "es": "Resultados de Nixpkgs local (búsqueda en línea no disponible)."},
    "Installing…": {"en": "Installing…", "es": "Instalando…"},
    "Removing…": {"en": "Removing…", "es": "Quitando…"},
    "Queued…": {"en": "Queued…", "es": "En cola…"},
    "Install {name}?": {"en": "Install {name}?", "es": "¿Instalar {name}?"},
    "Remove {name}?": {"en": "Remove {name}?", "es": "¿Quitar {name}?"},
    "{name} will be installed permanently on dvilOS.": {"en": "{name} will be installed permanently on dvilOS.", "es": "{name} se instalará de forma permanente en dvilOS."},
    "{name} will be removed from dvilOS.": {"en": "{name} will be removed from dvilOS.", "es": "{name} se quitará de dvilOS."},
    "Installing {name}…": {"en": "Installing {name}…", "es": "Instalando {name}…"},
    "Removing {name}…": {"en": "Removing {name}…", "es": "Quitando {name}…"},
    "({count} queued)": {"en": "({count} queued)", "es": "({count} en cola)"},
    "View log": {"en": "View log", "es": "Ver registro"},
    "dvilOS Store log": {"en": "dvilOS Store log", "es": "Registro de dvilOS Store"},
    "{name} installed successfully.": {"en": "{name} installed successfully.", "es": "{name} se ha instalado correctamente."},
    "{name} removed successfully.": {"en": "{name} removed successfully.", "es": "{name} se ha quitado correctamente."},
    "Could not prepare changes for {name}: {err}": {"en": "Could not prepare changes for {name}: {err}", "es": "No se pudieron preparar los cambios para {name}: {err}"},
    "Wait for the current and queued application changes to finish before closing dvilOS Store.": {"en": "Wait for the current and queued application changes to finish before closing dvilOS Store.", "es": "Espera a que terminen los cambios de aplicaciones actuales y en cola antes de cerrar dvilOS Store."},
    "Updates": {"en": "Updates", "es": "Actualizaciones"},
    "Updates ({count})": {"en": "Updates ({count})", "es": "Actualizaciones ({count})"},
    "Check for updates": {"en": "Check for updates", "es": "Buscar actualizaciones"},
    "Update all": {"en": "Update all", "es": "Actualizar todo"},
    "Checking for updates…": {"en": "Checking for updates…", "es": "Buscando actualizaciones…"},
    "All applications are up to date.": {"en": "All applications are up to date.", "es": "Todas las aplicaciones están actualizadas."},
    "1 update available.": {"en": "1 update available.", "es": "1 actualización disponible."},
    "{count} updates available.": {"en": "{count} updates available.", "es": "{count} actualizaciones disponibles."},
    'Click "Check for updates" to check if newer versions are available.': {"en": 'Click "Check for updates" to check if newer versions are available.', "es": "Pulsa «Buscar actualizaciones» para comprobar si hay versiones nuevas."},
    "No updatable applications installed.": {"en": "No updatable applications installed.", "es": "No hay aplicaciones actualizables instaladas."},
    "Could not check for updates: {err}": {"en": "Could not check for updates: {err}", "es": "No se pudieron buscar actualizaciones: {err}"},
    "Keep this version": {"en": "Keep this version", "es": "Mantener esta versión"},
    "Release hold": {"en": "Release hold", "es": "Quitar retención"},
    "Choose version": {"en": "Choose version", "es": "Elegir versión"},
    "Held": {"en": "Held", "es": "Retenida"},
    "Auto-held": {"en": "Auto-held", "es": "Retenida automáticamente"},
    "{current} (held, {available} available)": {"en": "{current} (held, {available} available)", "es": "{current} (retenida, disponible {available})"},
    "{current} (held)": {"en": "{current} (held)", "es": "{current} (retenida)"},
    "{current} — Up to date": {"en": "{current} — Up to date", "es": "{current} — Actualizada"},
    "{current} → {available}": {"en": "{current} → {available}", "es": "{current} → {available}"},
    "Update all applications?": {"en": "Update all applications?", "es": "¿Actualizar todas las aplicaciones?"},
    "Update {count} application(s) to the latest Nixpkgs commit? Held applications will stay on their current version.": {"en": "Update {count} application(s) to the latest Nixpkgs commit? Held applications will stay on their current version.", "es": "¿Actualizar {count} aplicación(es) al último commit de Nixpkgs? Las aplicaciones retenidas mantendrán su versión actual."},
    "Updating applications…": {"en": "Updating applications…", "es": "Actualizando aplicaciones…"},
    "Applications updated successfully.": {"en": "Applications updated successfully.", "es": "Aplicaciones actualizadas correctamente."},
    "{name} could not be updated and stays on {version}.": {"en": "{name} could not be updated and stays on {version}.", "es": "{name} no se pudo actualizar, se queda en {version}."},
    "Other applications were updated successfully.": {"en": "Other applications were updated successfully.", "es": "El resto de aplicaciones se actualizaron correctamente."},
    "Holding {name}…": {"en": "Holding {name}…", "es": "Reteniendo {name}…"},
    "Releasing hold on {name}…": {"en": "Releasing hold on {name}…", "es": "Quitando retención de {name}…"},
    "Changing version of {name}…": {"en": "Changing version of {name}…", "es": "Cambiando versión de {name}…"},
    "{name} is now held at version {version}.": {"en": "{name} is now held at version {version}.", "es": "{name} se mantiene en la versión {version}."},
    "Hold removed from {name}.": {"en": "Hold removed from {name}.", "es": "Se quitó la retención de {name}."},
    "Version of {name} updated.": {"en": "Version of {name} updated.", "es": "Versión de {name} actualizada."},
    "Choose version for {name}": {"en": "Choose version for {name}", "es": "Elegir versión para {name}"},
    "Select one of the previously used Nixpkgs commits for {name}:": {"en": "Select one of the previously used Nixpkgs commits for {name}:", "es": "Selecciona uno de los commits de Nixpkgs usados anteriormente para {name}:"},
    "Apply version": {"en": "Apply version", "es": "Aplicar versión"},
    "No previous commits recorded in history yet.": {"en": "No previous commits recorded in history yet.", "es": "Todavía no hay commits anteriores registrados en el historial."},
    "(current)": {"en": "(current)", "es": "(actual)"},
    "Latest available": {"en": "Latest available", "es": "Última disponible"},
    "Export apps…": {"en": "Export apps…", "es": "Exportar apps…"},
    "Import apps…": {"en": "Import apps…", "es": "Importar apps…"},
    "Export installed applications": {"en": "Export installed applications", "es": "Exportar aplicaciones instaladas"},
    "Import applications": {"en": "Import applications", "es": "Importar aplicaciones"},
    "dvilOS Apps (*.json)": {"en": "dvilOS Apps (*.json)", "es": "Apps de dvilOS (*.json)"},
    "Applications exported to {path}.": {"en": "Applications exported to {path}.", "es": "Aplicaciones exportadas a {path}."},
    "Could not export applications: {err}": {"en": "Could not export applications: {err}", "es": "No se pudieron exportar las aplicaciones: {err}"},
    "Invalid export file: {err}": {"en": "Invalid export file: {err}", "es": "Archivo de exportación no válido: {err}"},
    "Import applications?": {"en": "Import applications?", "es": "¿Importar aplicaciones?"},
    "This will replace your installed Store applications ({apps} apps, {holds} held) and rebuild the system.": {"en": "This will replace your installed Store applications ({apps} apps, {holds} held) and rebuild the system.", "es": "Esto reemplazará tus aplicaciones instaladas de la tienda ({apps} apps, {holds} retenidas) y reconstruirá el sistema."},
    "Import": {"en": "Import", "es": "Importar"},
    "Importing applications…": {"en": "Importing applications…", "es": "Importando aplicaciones…"},
    "Applications imported successfully.": {"en": "Applications imported successfully.", "es": "Aplicaciones importadas correctamente."},
    "Unknown version": {"en": "Unknown version", "es": "Versión desconocida"},
    "Commit {rev}": {"en": "Commit {rev}", "es": "Commit {rev}"},
    "Apps pin: {rev}": {"en": "Apps pin: {rev}", "es": "Pin de apps: {rev}"},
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


NETWORK_CHECK_URLS = (
    "https://cache.nixos.org/nix-cache-info",
    "https://github.com",
    "https://search.nixos.org",
)
OFFLINE_TITLE = "No internet connection"
OFFLINE_MESSAGE = "Could not connect. Check your network connection and try again."

NETWORK_ERROR_RE = re.compile(
    r"could not resolve host|couldn't resolve host|could not resolve hostname|"
    r"unable to download|failed to download|error downloading|"
    r"temporary failure in name resolution|name or service not known|"
    r"nodename nor servname|no address associated with hostname|"
    r"network is unreachable|network unreachable|no route to host|"
    r"failed to connect|couldn't connect|could not connect|connection refused|"
    r"connection timed out|connection reset|connection aborted|"
    r"operation timed out|timed out|timeout was reached|"
    r"ssl connect error|tls connection|transfer closed|"
    r"curl error|urlopen error|remote end closed|"
    r"unable to download|some substitutes for the outputs|"
    r"failed to fetch|cannot connect|could not fetch|"
    r"no se pudo resolver|la red es inaccesible",
    re.IGNORECASE,
)


def has_internet_connection(timeout: float = 2.5) -> bool:
    """Return quickly if any service used by the store is reachable."""
    online = threading.Event()
    finished = threading.Event()
    lock = threading.Lock()
    remaining = [len(NETWORK_CHECK_URLS)]

    def probe(url: str) -> None:
        try:
            req = urllib.request.Request(
                url, method="HEAD", headers={"User-Agent": "dvilOS-Store/1.0"}
            )
            with urllib.request.urlopen(req, timeout=timeout):
                online.set()
        except urllib.error.HTTPError as exc:
            # An HTTP response still proves that the server is reachable.
            exc.close()
            online.set()
        except Exception:
            pass
        finally:
            with lock:
                remaining[0] -= 1
                if remaining[0] == 0:
                    finished.set()

    for url in NETWORK_CHECK_URLS:
        threading.Thread(target=probe, args=(url,), daemon=True).start()

    deadline = time.monotonic() + timeout
    while not online.is_set() and not finished.is_set():
        left = deadline - time.monotonic()
        if left <= 0:
            break
        online.wait(min(0.05, left))
    return online.is_set()


def is_network_error(output: str) -> bool:
    return bool(output and NETWORK_ERROR_RE.search(output))


def failure_is_offline(output: str) -> bool:
    """Classify a failed operation, ignoring transient warnings when online."""
    if not is_network_error(output):
        return False
    if not has_internet_connection():
        return True
    # The connection may have recovered, but the operation still failed.
    errors = [
        line for line in output.splitlines()
        if re.match(r"\s*(error:|error\b)", line, re.IGNORECASE)
    ]
    return any(is_network_error(line) for line in errors) or not errors




# Hardcoded light colors of the catalog cards, replaced when the system uses a dark scheme.
DARK_STYLE_OVERRIDES = """
            #catalogScroll, #catalogCanvas {
                background: palette(window);
            }
            #catalogCard {
                background: palette(base);
                border: 1px solid palette(mid);
            }
            #catalogCard:hover {
                border-color: rgba(0, 122, 255, 0.7);
                background: palette(base);
            }
            #catalogCard #appName {
                color: palette(window-text);
            }
            #catalogCard #mutedText {
                color: palette(placeholder-text);
            }
            #catalogCard #catTag {
                background: palette(alternate-base);
                color: palette(placeholder-text);
            }
            #catalogCard #secondaryBtn {
                background: palette(button);
                border: 1px solid palette(mid);
                color: palette(button-text);
            }
            #catalogCard #secondaryBtn:hover {
                background: palette(midlight);
            }
            #catalogCard #secondaryBtn:disabled {
                background: palette(window);
                color: palette(placeholder-text);
            }
            #badgeInstalled {
                color: #4ade80;
            }
            #badgePendingAdd {
                color: #ffb340;
            }
            #badgePendingRemove {
                color: #ff6961;
            }
            #dangerBtn {
                color: #ff6961;
            }
"""


def system_prefers_dark() -> bool:
    """True when the active Qt/Plasma color scheme has a dark window background."""
    window = QApplication.palette().color(QPalette.ColorRole.Window)
    return window.lightness() < 128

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
            except Exception as exc:
                if self._cancelled.is_set():
                    return
                if not has_internet_connection():
                    raise ConnectionError(OFFLINE_MESSAGE) from exc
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
                if isinstance(exc, ConnectionError) or failure_is_offline(str(exc)):
                    self.failed_search.emit(OFFLINE_MESSAGE, self.generation)
                else:
                    self.failed_search.emit(str(exc), self.generation)


# Retain canceled workers until they finish; Qt must not destroy a running QThread.
_ACTIVE_SEARCH_THREADS: set[NixSearchThread] = set()


def _prune_search_threads() -> None:
    for thread in list(_ACTIVE_SEARCH_THREADS):
        if thread.isFinished() and thread.wait(0):
            _ACTIVE_SEARCH_THREADS.discard(thread)


class StoreJob:
    def __init__(
        self,
        key: str,
        name: str,
        action: str,
        plan: dict[str, Any],
        aliases: set[str] | None = None,
    ) -> None:
        self.key = key
        self.name = name
        self.action = action
        self.plan = plan
        self.aliases = aliases or {key}
        self.plan_path: str | None = None
        self.proc: QProcess | None = None
        self.decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self.output = ""


class LogDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("dvilOS Store log"))
        self.resize(680, 440)
        self.setModal(False)
        self.setWindowModality(Qt.WindowModality.NonModal)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        mono = QFont("monospace")
        mono.setStyleHint(QFont.StyleHint.Monospace)
        mono.setPointSize(9)
        self.log.setFont(mono)
        layout.addWidget(self.log, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        close_btn = QPushButton(tr("Close"))
        close_btn.clicked.connect(self.close)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

    def append(self, text: str) -> None:
        if not text:
            return
        bar = self.log.verticalScrollBar()
        follow = bar.value() >= bar.maximum() - 4
        cursor = self.log.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(text)
        if follow:
            bar.setValue(bar.maximum())


class CategoryFlowLayout(QLayout):
    """Keep category filters on one line when possible and wrap them in narrow windows."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._items = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(8)

    def addItem(self, item) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._arrange(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._arrange(rect, True)

    def sizeHint(self) -> QSize:
        items = [item for item in self._items if item.widget() is not None]
        width = sum(item.sizeHint().width() for item in items)
        width += self.spacing() * max(0, len(items) - 1)
        height = max((item.sizeHint().height() for item in items), default=0)
        return QSize(width, height)

    def minimumSize(self) -> QSize:
        size = QSize(0, 0)
        for item in self._items:
            if item.widget() is not None:
                size = size.expandedTo(item.minimumSize())
        return size

    def _arrange(self, rect: QRect, apply: bool) -> int:
        x, y = rect.x(), rect.y()
        line_height = 0
        for item in self._items:
            widget = item.widget()
            if widget is None or widget.isHidden():
                continue
            hint = item.sizeHint()
            if x > rect.x() and x + hint.width() > rect.x() + rect.width():
                x = rect.x()
                y += line_height + self.spacing()
                line_height = 0
            if apply:
                item.setGeometry(QRect(x, y, hint.width(), hint.height()))
            x += hint.width() + self.spacing()
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y()



class UpdateCheckThread(QThread):
    done = pyqtSignal(dict)
    failed = pyqtSignal(str)

    def __init__(
        self,
        installed_apps: list[dict[str, Any]],
        pins: dict[str, Any],
        base_pin: dict[str, str] | None,
    ) -> None:
        super().__init__()
        self.installed_apps = installed_apps
        self.pins = pins
        self.base_pin = base_pin

    def run(self) -> None:
        try:
            latest_rev = fetch_latest_unstable_rev(timeout=15.0)
            latest_pin = prefetch_nixpkgs_rev(latest_rev, timeout=240)

            # Group installed apps by their current effective pin
            by_pin: dict[str, tuple[dict[str, str], dict[str, str]]] = {}
            app_pin_map: dict[str, tuple[dict[str, str] | None, dict[str, Any] | None]] = {}
            all_attrs: dict[str, str] = {}

            for app in self.installed_apps:
                key = app["key"]
                attr = app["attr"]
                all_attrs[key] = attr
                eff_pin, hold = effective_pin_for(self.pins, key, self.base_pin)
                app_pin_map[key] = (eff_pin, hold)
                if eff_pin is not None:
                    rev = eff_pin["rev"]
                    if rev not in by_pin:
                        by_pin[rev] = (eff_pin, {})
                    by_pin[rev][1][key] = attr

            current_versions: dict[str, str | None] = {}
            for _rev, (pin, attrs) in by_pin.items():
                current_versions.update(eval_versions_for_pin(pin, attrs, timeout=90))

            if latest_pin["rev"] in by_pin and set(by_pin[latest_pin["rev"]][1].keys()) == set(all_attrs.keys()):
                latest_versions = dict(current_versions)
            else:
                latest_versions = eval_versions_for_pin(latest_pin, all_attrs, timeout=90)

            rows: list[dict[str, Any]] = []
            available_count = 0
            for app in self.installed_apps:
                key = app["key"]
                eff_pin, hold = app_pin_map.get(key, (None, None))
                cur_ver = current_versions.get(key) or (hold.get("version") if hold else None)
                lat_ver = latest_versions.get(key)
                has_update = bool(cur_ver and lat_ver and cur_ver != lat_ver)
                if has_update and not hold:
                    available_count += 1
                rows.append({
                    "key": key,
                    "name": app["name"],
                    "attr": app["attr"],
                    "icon": app.get("icon"),
                    "currentVersion": cur_ver or "",
                    "latestVersion": lat_ver or "",
                    "currentPin": eff_pin,
                    "hold": hold,
                    "hasUpdate": has_update,
                })

            checked_at = now_iso()
            result = {
                "latestPin": latest_pin,
                "rows": rows,
                "availableCount": available_count,
                "checkedAt": checked_at,
                "latestVersions": {k: v for k, v in latest_versions.items() if v},
                "currentVersions": {k: v for k, v in current_versions.items() if v},
            }
            try:
                UPDATES_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
                UPDATES_CACHE_FILE.write_text(
                    json.dumps(
                        {
                            "availableCount": available_count,
                            "checkedAt": checked_at,
                            "latestRev": latest_pin["rev"],
                            "apps": [
                                {
                                    "key": r["key"],
                                    "name": r["name"],
                                    "currentVersion": r["currentVersion"],
                                    "latestVersion": r["latestVersion"],
                                }
                                for r in rows
                                if r["hasUpdate"] and not r["hold"]
                            ],
                        },
                        indent=2,
                        ensure_ascii=False,
                    ),
                    encoding="utf-8",
                )
            except OSError:
                pass
            self.done.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class ChooseVersionDialog(QDialog):
    def __init__(
        self,
        app_name: str,
        app_key: str,
        current_rev: str | None,
        entries: list[dict[str, Any]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Choose version for {name}", name=app_name))
        self.resize(520, 360)
        self.selected_entry: dict[str, Any] | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        lbl = QLabel(tr("Select one of the previously used Nixpkgs commits for {name}:", name=app_name))
        lbl.setWordWrap(True)
        lbl.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(lbl)

        self.list_widget = QListWidget()
        self.list_widget.setAlternatingRowColors(True)
        for entry in entries:
            rev = entry["rev"]
            ver = (entry.get("versions") or {}).get(app_key) or entry.get("version") or tr("Unknown version")
            date_str = str(entry.get("date") or "")[:16].replace("T", " ")
            tag = f" {tr('(current)')}" if current_rev and rev == current_rev else ""
            extra = f" — {entry['label']}" if entry.get("label") else ""
            text = f"{ver}   ·   {rev[:8]}"
            if date_str:
                text += f" ({date_str})"
            text += f"{extra}{tag}"
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, entry)
            self.list_widget.addItem(item)
            if current_rev and rev == current_rev:
                self.list_widget.setCurrentItem(item)
        if self.list_widget.currentRow() < 0 and self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)
        layout.addWidget(self.list_widget, 1)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel_btn = QPushButton(tr("Cancel"))
        cancel_btn.clicked.connect(self.reject)
        btns.addWidget(cancel_btn)
        apply_btn = QPushButton(tr("Apply version"))
        apply_btn.setObjectName("primaryBtn")
        apply_btn.clicked.connect(self._accept_selected)
        apply_btn.setEnabled(self.list_widget.count() > 0)
        btns.addWidget(apply_btn)
        layout.addLayout(btns)

    def _accept_selected(self) -> None:
        item = self.list_widget.currentItem()
        if item is not None:
            self.selected_entry = item.data(Qt.ItemDataRole.UserRole)
            self.accept()


class StoreWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(tr("dvilOS Store"))
        self.setWindowIcon(resolve_icon("system-software-install"))
        self.resize(1060, 720)
        self.setMinimumSize(640, 520)

        self.live_mode = is_live_mode()
        self.catalog_apps: list[dict[str, Any]] = []
        self.catalog_categories: dict[str, Any] = {}
        self.active_modules: set[str] = set()
        self.extra_packages: set[str] = set()
        self.apps_pins: dict[str, Any] = load_apps_pins()
        self.base_nixpkgs_pin: dict[str, str] | None = read_base_nixpkgs_pin()
        self.update_check_thread: UpdateCheckThread | None = None
        self.update_rows: list[dict[str, Any]] = []
        self.latest_nixpkgs_pin: dict[str, str] | None = None
        self.latest_versions: dict[str, str] = {}
        self.updates_checked = False
        self.updates_available_count = 0
        self.selected_category: str | None = None
        self.nixpkgs_results: list[dict[str, str]] = []

        self.active_job: StoreJob | None = None
        self.job_queue: list[StoreJob] = []
        self.log_dialog: LogDialog | None = None
        self._confirming = False

        self.fetch_thread: CatalogFetchThread | None = None
        self.search_thread: NixSearchThread | None = None
        self.search_generation = 0
        self.active_trials: dict[str, QProcess] = {}
        self._closing = False

        self._build_ui()
        self._apply_styles()
        self.installEventFilter(self)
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
        header_outer = QVBoxLayout(header)
        header_outer.setContentsMargins(20, 14, 20, 14)
        header_outer.setSpacing(10)
        hl = QHBoxLayout()
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(12)
        header_outer.addLayout(hl)
        self.header_layout = hl
        self.header_compact_layout = QHBoxLayout()
        self.header_compact_layout.setContentsMargins(0, 0, 0, 0)
        self.header_compact_layout.setSpacing(12)
        header_outer.addLayout(self.header_compact_layout)
        self._header_compact = False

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
        self.btn_tab_updates = QPushButton(tr("Updates"))
        self.btn_tab_nixpkgs = QPushButton(tr("Nixpkgs (Advanced)"))
        for idx, btn in enumerate((self.btn_tab_catalog, self.btn_tab_installed, self.btn_tab_updates, self.btn_tab_nixpkgs)):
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
        self.refresh_btn.clicked.connect(self._on_refresh_clicked)
        hl.addWidget(self.refresh_btn)
        self.header_icon = icon_lbl
        self.header_title = title
        self.header_seg = seg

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
        self.cat_bar_layout = CategoryFlowLayout(self.cat_bar_widget)
        cat_policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        cat_policy.setHeightForWidth(True)
        self.cat_bar_widget.setSizePolicy(cat_policy)
        self.cat_bar_layout.setContentsMargins(0, 0, 0, 0)
        self.cat_bar_layout.setSpacing(8)
        p0l.addWidget(self.cat_bar_widget)

        self.catalog_scroll = QScrollArea()
        self.catalog_scroll.setObjectName("catalogScroll")
        self.catalog_scroll.setWidgetResizable(True)
        self.catalog_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.catalog_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.catalog_container = QWidget()
        self.catalog_container.setObjectName("catalogCanvas")
        self.catalog_container.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.catalog_list_layout = QGridLayout(self.catalog_container)
        self.catalog_list_layout.setContentsMargins(16, 16, 16, 16)
        self.catalog_list_layout.setHorizontalSpacing(14)
        self.catalog_list_layout.setVerticalSpacing(14)
        self._catalog_cols = 4
        self.catalog_scroll.setWidget(self.catalog_container)
        p0l.addWidget(self.catalog_scroll, 1)
        self.stack.addWidget(p0)

        p1 = QWidget()
        p1l = QVBoxLayout(p1)
        p1l.setContentsMargins(20, 14, 20, 14)
        p1l.setSpacing(10)

        inst_top = QHBoxLayout()
        inst_top.setSpacing(8)
        self.installed_pin_lbl = QLabel("")
        self.installed_pin_lbl.setObjectName("mutedText")
        inst_top.addWidget(self.installed_pin_lbl)
        inst_top.addStretch(1)
        self.export_apps_btn = QPushButton(tr("Export apps…"))
        self.export_apps_btn.setObjectName("secondaryBtn")
        self.export_apps_btn.clicked.connect(self._export_apps)
        inst_top.addWidget(self.export_apps_btn)
        self.import_apps_btn = QPushButton(tr("Import apps…"))
        self.import_apps_btn.setObjectName("secondaryBtn")
        self.import_apps_btn.setEnabled(not self.live_mode)
        self.import_apps_btn.clicked.connect(self._import_apps)
        inst_top.addWidget(self.import_apps_btn)
        p1l.addLayout(inst_top)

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

        p_upd = QWidget()
        p_updl = QVBoxLayout(p_upd)
        p_updl.setContentsMargins(20, 14, 20, 14)
        p_updl.setSpacing(12)

        upd_top = QHBoxLayout()
        upd_top.setSpacing(10)
        self.updates_status_lbl = QLabel(
            tr('Click "Check for updates" to check if newer versions are available.')
        )
        self.updates_status_lbl.setObjectName("mutedText")
        self.updates_status_lbl.setWordWrap(True)
        self.updates_status_lbl.setTextFormat(Qt.TextFormat.PlainText)
        upd_top.addWidget(self.updates_status_lbl, 1)

        self.check_updates_btn = QPushButton(tr("Check for updates"))
        self.check_updates_btn.setObjectName("secondaryBtn")
        self.check_updates_btn.clicked.connect(lambda: self.check_for_updates(silent=False))
        upd_top.addWidget(self.check_updates_btn)

        self.update_all_btn = QPushButton(tr("Update all"))
        self.update_all_btn.setObjectName("primaryBtn")
        self.update_all_btn.setEnabled(False)
        self.update_all_btn.clicked.connect(self._request_update_all)
        upd_top.addWidget(self.update_all_btn)
        p_updl.addLayout(upd_top)

        self.updates_progress = QProgressBar()
        self.updates_progress.setRange(0, 0)
        self.updates_progress.setTextVisible(False)
        self.updates_progress.setFixedHeight(6)
        self.updates_progress.hide()
        p_updl.addWidget(self.updates_progress)

        self.updates_scroll = QScrollArea()
        self.updates_scroll.setWidgetResizable(True)
        self.updates_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.updates_container = QWidget()
        self.updates_list_layout = QVBoxLayout(self.updates_container)
        self.updates_list_layout.setContentsMargins(0, 0, 6, 0)
        self.updates_list_layout.setSpacing(10)
        self.updates_scroll.setWidget(self.updates_container)
        p_updl.addWidget(self.updates_scroll, 1)
        self.stack.addWidget(p_upd)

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
        self.view_log_btn = QPushButton(tr("View log"))
        self.view_log_btn.setObjectName("secondaryBtn")
        self.view_log_btn.clicked.connect(self._show_log)
        self.view_log_btn.hide()
        fl.addWidget(self.view_log_btn)
        main.addWidget(footer)

    def eventFilter(self, watched, event) -> bool:
        # Re-apply styles when the system switches between light and dark schemes.
        # (Watching via event filter instead of overriding changeEvent.)
        if watched is self and event.type() in (
            QEvent.Type.ApplicationPaletteChange,
            QEvent.Type.PaletteChange,
            QEvent.Type.ThemeChange,
        ):
            if hasattr(self, "footer_lbl"):
                self._apply_styles()
        return super().eventFilter(watched, event)

    def _apply_styles(self) -> None:
        dark = system_prefers_dark()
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
            #catalogScroll, #catalogCanvas {
                background: #f5f5f7;
                border: none;
            }
            #catalogCard {
                background: #ffffff;
                border: 1px solid rgba(0, 0, 0, 0.09);
                border-radius: 12px;
            }
            #catalogCard:hover {
                border-color: rgba(0, 122, 255, 0.45);
                background: #ffffff;
            }
            #catalogCard QLabel {
                background: transparent;
                border: none;
            }
            #catalogCard #appName {
                font-size: 14px;
                font-weight: 700;
                color: #1d1d1f;
            }
            #catalogCard #mutedText {
                font-size: 12px;
                color: #6e6e73;
            }
            #catalogCard #catTag {
                font-size: 11px;
                padding: 2px 8px;
                border-radius: 8px;
                background: #f0f0f3;
                border: none;
                color: #636366;
            }
            #catalogCard QPushButton {
                padding: 0px 6px;
                min-height: 30px;
                max-height: 30px;
            }
            #catalogCard #primaryBtn {
                border: 1px solid #007AFF;
            }
            #catalogCard #primaryBtn:hover {
                border-color: #0066d6;
            }
            #catalogCard #primaryBtn:disabled {
                border-color: palette(mid);
            }
            #catalogCard #secondaryBtn {
                background: #f2f2f5;
                border: 1px solid rgba(0, 0, 0, 0.08);
                color: #1d1d1f;
                font-weight: 500;
            }
            #catalogCard #secondaryBtn:hover {
                background: #e8e8ed;
            }
            #catalogCard #secondaryBtn:disabled {
                background: #f5f5f7;
                color: #8e8e93;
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
            #footerBar {
                border-top: 1px solid palette(mid);
            }
            """
            + (DARK_STYLE_OVERRIDES if dark else "")
        )

    def _on_tab_changed(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)
        self.search_input.setVisible(idx in (0, 1))
        self._sync_header()
        if idx == 0:
            QTimer.singleShot(0, self._sync_catalog_columns)
        elif idx == 2 and not self.updates_checked and self.update_check_thread is None:
            self.check_for_updates(silent=True)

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
                        self._set_status(tr("Local catalog loaded ({count} applications)", count=len(self.catalog_apps)))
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
        self.apps_pins = load_apps_pins()
        self.base_nixpkgs_pin = read_base_nixpkgs_pin()

    def _show_offline_dialog(self) -> None:
        if self._closing or getattr(self, "_offline_dialog_open", False):
            return
        self._offline_dialog_open = True
        try:
            QMessageBox.warning(self, tr(OFFLINE_TITLE), tr(OFFLINE_MESSAGE))
        finally:
            self._offline_dialog_open = False

    def _require_network(self) -> bool:
        if has_internet_connection():
            return True
        self._set_status(tr(OFFLINE_MESSAGE))
        self._show_offline_dialog()
        return False

    def _on_refresh_clicked(self) -> None:
        if self.stack.currentIndex() == 2:
            self.check_for_updates(silent=False)
        else:
            self.refresh_catalog(silent=False)

    def refresh_catalog(self, silent: bool = False) -> None:
        if self.fetch_thread and self.fetch_thread.isRunning():
            return
        if not silent and not self._require_network():
            self.refresh_btn.setEnabled(True)
            return
        self.refresh_btn.setEnabled(False)
        if not silent:
            self._set_status(tr("Updating catalog from GitHub…"))
        self.fetch_thread = CatalogFetchThread()
        self.fetch_thread.loaded.connect(self._on_catalog_loaded)
        self.fetch_thread.failed.connect(lambda err: self._on_catalog_failed(err, silent))
        self.fetch_thread.start()

    def _on_catalog_loaded(self, data: dict[str, Any], msg: str) -> None:
        self.refresh_btn.setEnabled(True)
        self._set_catalog(data)
        self._set_status(tr("{msg} ({count} applications)", msg=msg, count=len(self.catalog_apps)))
        self._render_all()

    def _on_catalog_failed(self, err: str, silent: bool) -> None:
        self.refresh_btn.setEnabled(True)
        if silent:
            self._set_status(tr("Cannot connect to GitHub; using local catalog ({count} applications)", count=len(self.catalog_apps)))
        elif failure_is_offline(err) or not has_internet_connection():
            self._set_status(tr("Cannot connect to GitHub; using local catalog ({count} applications)", count=len(self.catalog_apps)))
            self._show_offline_dialog()
        else:
            self._set_status(tr("Could not update the catalog ({err}); using local copy.", err=err))

    def _is_catalog_app_installed(self, app: dict[str, Any]) -> bool:
        mod = app.get("moduleId")
        attr = app.get("attr")
        return (bool(mod) and mod in self.active_modules) or (bool(attr) and attr in self.extra_packages)

    def _catalog_aliases(self, app: dict[str, Any]) -> set[str]:
        aliases: set[str] = set()
        if app.get("moduleId"):
            aliases.add(f"module:{app['moduleId']}")
        if app.get("attr"):
            aliases.add(f"package:{app['attr']}")
        if app.get("type", "nixpkgs") == "module" and app.get("tryAttr"):
            aliases.add(f"package:{app['tryAttr']}")
        if not aliases:
            aliases.add(f"app:{app.get('id', '')}")
        return aliases

    def _nixpkgs_aliases(self, attr: str) -> set[str]:
        aliases = {f"package:{attr}"}
        for app in self.catalog_apps:
            if app.get("attr") == attr or (
                app.get("type", "nixpkgs") == "module" and app.get("tryAttr") == attr
            ):
                aliases.update(self._catalog_aliases(app))
        return aliases

    def _trial_active_for(self, aliases: set[str]) -> bool:
        for attr in self.active_trials:
            if f"package:{attr}" in aliases:
                return True
            for app in self.catalog_apps:
                if app.get("tryAttr") == attr and self._catalog_aliases(app) & aliases:
                    return True
        return False

    def _find_job(self, aliases: set[str]) -> StoreJob | None:
        jobs = ([self.active_job] if self.active_job is not None else []) + self.job_queue
        for job in jobs:
            if job.aliases & aliases:
                return job
        return None

    @staticmethod
    def _empty_plan() -> dict[str, Any]:
        return {
            "addModules": [],
            "removeModules": [],
            "addPackages": [],
            "removePackages": [],
            "locale": detect_locale()[0],
        }

    def _catalog_job(self, app: dict[str, Any]) -> StoreJob | None:
        mod = app.get("moduleId")
        attr = app.get("attr")
        app_type = app.get("type", "nixpkgs")
        plan = self._empty_plan()
        installed = self._is_catalog_app_installed(app)
        if installed:
            if mod and mod in self.active_modules:
                plan["removeModules"].append(str(mod))
            if attr and attr in self.extra_packages:
                plan["removePackages"].append(str(attr))
        elif app_type == "module" and mod:
            plan["addModules"].append(str(mod))
        elif attr:
            plan["addPackages"].append(str(attr))
        else:
            return None
        key = f"module:{mod}" if app_type == "module" and mod else f"package:{attr}"
        name = resolve_text(app.get("name", app.get("id", "")), detect_locale())
        return StoreJob(key, name, "remove" if installed else "install", plan, self._catalog_aliases(app))

    def _nixpkgs_job(self, attr: str) -> StoreJob:
        plan = self._empty_plan()
        installed = attr in self.extra_packages
        plan["removePackages" if installed else "addPackages"].append(attr)
        return StoreJob(
            f"package:{attr}",
            attr,
            "remove" if installed else "install",
            plan,
            self._nixpkgs_aliases(attr),
        )

    def _toggle_catalog_app(self, app: dict[str, Any]) -> None:
        self._request_job(self._catalog_aliases(app), lambda: self._catalog_job(app))

    def _toggle_nixpkgs_attr(self, attr: str) -> None:
        if not attr or not ATTR_RE.match(attr):
            return
        self._request_job(self._nixpkgs_aliases(attr), lambda: self._nixpkgs_job(attr))

    def _request_job(self, aliases: set[str], build_job) -> None:
        if self.live_mode or self._closing or self._confirming or self._find_job(aliases) is not None:
            return
        job = build_job()
        if job is None:
            return
        if job.action == "install" and self._trial_active_for(aliases):
            return
        installing = job.action == "install"
        # Removing an application can rebuild from files already in the Nix store.
        if installing and not self._require_network():
            return
        title = tr("Install {name}?", name=job.name) if installing else tr("Remove {name}?", name=job.name)
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Question)
        dialog.setWindowTitle(title)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(title)
        dialog.setInformativeText(
            tr("{name} will be installed permanently on dvilOS.", name=job.name)
            if installing
            else tr("{name} will be removed from dvilOS.", name=job.name)
        )
        confirm_btn = dialog.addButton(
            tr("Install") if installing else tr("Remove"),
            QMessageBox.ButtonRole.AcceptRole if installing else QMessageBox.ButtonRole.DestructiveRole,
        )
        cancel_btn = dialog.addButton(tr("Cancel"), QMessageBox.ButtonRole.RejectRole)
        dialog.setDefaultButton(confirm_btn if installing else cancel_btn)
        dialog.setEscapeButton(cancel_btn)
        self._confirming = True
        try:
            dialog.exec()
            confirmed = dialog.clickedButton() is confirm_btn
        finally:
            self._confirming = False
            dialog.deleteLater()
        if not confirmed or self.live_mode or self._closing or self._find_job(aliases) is not None:
            return
        current = build_job()
        if current is not None and current.action == "install" and self._trial_active_for(aliases):
            return
        if current is None or current.action != job.action:
            self._render_all()
            return
        self._enqueue_job(current)

    def _enqueue_job(self, job: StoreJob) -> None:
        if self.live_mode or self._closing or self._find_job(job.aliases) is not None:
            return
        if job.action == "install" and self._trial_active_for(job.aliases):
            return
        if self.active_job is None and not self.job_queue:
            self._start_job(job)
        else:
            self.job_queue.append(job)
            self._update_job_status()
            self._render_all()

    def _set_status(self, message: str) -> None:
        if self.active_job is not None:
            self._update_job_status()
        else:
            self.footer_lbl.setText(message)

    def _job_action_text(self, job: StoreJob) -> str:
        if job.action == "install":
            return tr("Installing {name}…", name=job.name)
        if job.action == "update_all":
            return tr("Updating applications…")
        if job.action == "hold":
            return tr("Holding {name}…", name=job.name)
        if job.action == "unhold":
            return tr("Releasing hold on {name}…", name=job.name)
        if job.action == "choose_version":
            return tr("Changing version of {name}…", name=job.name)
        if job.action == "import":
            return tr("Importing applications…")
        return tr("Removing {name}…", name=job.name)

    def _update_job_status(self) -> None:
        if self.active_job is not None:
            message = self._job_action_text(self.active_job)
            if self.job_queue:
                message += " " + tr("({count} queued)", count=len(self.job_queue))
            self.footer_lbl.setText(message)
        self._update_trial_progress()

    def _show_log(self) -> None:
        if self.log_dialog is None:
            return
        self.log_dialog.show()
        self.log_dialog.raise_()
        self.log_dialog.activateWindow()

    def _append_log(self, text: str) -> None:
        if self.log_dialog is None:
            self.log_dialog = LogDialog(self)
        self.log_dialog.append(text)
        self.view_log_btn.show()

    def _read_job_output(self, job: StoreJob, final: bool = False) -> None:
        if self.active_job is not job or job.proc is None:
            return
        data = bytes(job.proc.readAllStandardOutput())
        text = job.decoder.decode(data, final=final)
        job.output = (job.output + text)[-65536:]
        self._append_log(text)

    def _start_job(self, job: StoreJob) -> None:
        self.active_job = job
        needs_net = job.action in ("install", "update_all", "import", "choose_version") or (
            job.action == "unhold" and not job.plan.get("skipRebuild")
        )
        if needs_net and not has_internet_connection():
            self._finish_job(job, 1, start_error=tr(OFFLINE_MESSAGE))
            return
        previous = self.log_dialog is not None and bool(self.log_dialog.log.toPlainText())
        self._append_log(("\n" if previous else "") + self._job_action_text(job) + "\n")
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                prefix="dvilos-store-plan-",
                suffix=".json",
                delete=False,
                encoding="utf-8",
            ) as fh:
                job.plan_path = fh.name
                json.dump(job.plan, fh, indent=2)
            os.chmod(job.plan_path, 0o644)
        except OSError as exc:
            self._append_log(str(exc) + "\n")
            self._finish_job(job, 1, start_error=tr("Could not prepare changes for {name}: {err}", name=job.name, err=str(exc)))
            return

        proc = QProcess(self)
        job.proc = proc
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(lambda j=job: self._read_job_output(j))
        proc.finished.connect(lambda code, status, j=job: self._on_job_finished(j, code, status))
        proc.errorOccurred.connect(lambda err, j=job: self._on_job_error(j, err))
        self._update_job_status()
        self._render_all()
        try:
            proc.start(pkexec_bin(), ["/run/current-system/sw/bin/dvilos-store-apply", job.plan_path])
        except Exception as exc:
            self._append_log(str(exc) + "\n")
            self._finish_job(job, 1, start_error=tr("Could not start pkexec / dvilos-store-apply."))

    def _on_job_error(self, job: StoreJob, error: QProcess.ProcessError) -> None:
        if self.active_job is not job:
            return
        # A crash is followed by finished(); only FailedToStart ends the job here.
        if error == QProcess.ProcessError.FailedToStart:
            if job.proc is not None:
                self._append_log(job.proc.errorString() + "\n")
            self._finish_job(job, 1, start_error=tr("Could not start pkexec / dvilos-store-apply."))

    def _on_job_finished(self, job: StoreJob, code: int, status: QProcess.ExitStatus) -> None:
        if status != QProcess.ExitStatus.NormalExit and code == 0:
            code = 1
        self._finish_job(job, code)

    @staticmethod
    def _cleanup_job_plan(job: StoreJob) -> None:
        if job.plan_path:
            try:
                os.unlink(job.plan_path)
            except FileNotFoundError:
                pass
            except OSError:
                return
            job.plan_path = None

    def _finish_job(self, job: StoreJob, code: int, start_error: str | None = None) -> None:
        if self.active_job is not job:
            return
        self._read_job_output(job, final=True)
        self._cleanup_job_plan(job)
        offline = start_error == tr(OFFLINE_MESSAGE)
        if not offline and not start_error and code not in (0, 126, 127):
            offline = failure_is_offline(job.output)
        if offline:
            message = tr(OFFLINE_MESSAGE)
        elif start_error:
            message = start_error
        elif code == 0:
            apply_result: dict[str, Any] = {}
            for line in reversed(job.output.splitlines()):
                if line.startswith("DVILOS_APPLY_RESULT:"):
                    try:
                        apply_result = json.loads(line[len("DVILOS_APPLY_RESULT:"):])
                    except ValueError:
                        pass
                    break
            if job.action == "install":
                message = tr("{name} installed successfully.", name=job.name)
            elif job.action == "update_all":
                auto_held = apply_result.get("autoHeld") or []
                if auto_held:
                    parts = [
                        tr("{name} could not be updated and stays on {version}.", name=item.get("name", ""), version=item.get("version") or "?")
                        for item in auto_held
                    ]
                    message = " ".join(parts)
                    QTimer.singleShot(0, lambda p=parts: self._show_auto_hold_dialog(p))
                else:
                    message = tr("Applications updated successfully.")
            elif job.action == "hold":
                ver = job.plan.get("_metaVersion") or "?"
                message = tr("{name} is now held at version {version}.", name=job.name, version=ver)
            elif job.action == "unhold":
                message = tr("Hold removed from {name}.", name=job.name)
            elif job.action == "choose_version":
                message = tr("Version of {name} updated.", name=job.name)
            elif job.action == "import":
                message = tr("Applications imported successfully.")
            else:
                message = tr("{name} removed successfully.", name=job.name)
        elif code in (126, 127):
            message = tr("Authorization canceled by the user.")
        else:
            message = tr(
                "Error applying changes (code {exit_code}). The previous configuration was restored.",
                exit_code=code,
            )
        self._append_log(message + "\n")
        if job.proc is not None:
            job.proc.deleteLater()
            job.proc = None
        self.active_job = None
        try:
            self._reload_installed()
            if code == 0 and job.action in ("update_all", "hold", "unhold", "choose_version", "import", "install", "remove"):
                self._sync_update_rows_after_change(job.action)
        finally:
            self.footer_lbl.setText(message)
            if self.job_queue and not self._closing:
                self._start_job(self.job_queue.pop(0))
            self._update_trial_progress()
            self._render_all()
        if offline:
            QTimer.singleShot(0, self._show_offline_dialog)

    def _update_trial_progress(self) -> None:
        self.trial_progress.setVisible(self.active_job is not None or bool(self.active_trials))

    def _try_package(self, attr: str, label: str) -> None:
        if not attr or not ATTR_RE.match(attr):
            return
        if attr in self.active_trials or self._closing:
            return
        if self._find_job(self._nixpkgs_aliases(attr)) is not None:
            return
        if not self._require_network():
            return
        self._set_status(tr("Downloading and opening {label} (nix run nixpkgs#{attr})…", label=label, attr=attr))
        proc = QProcess(self)
        env = proc.processEnvironment()
        for k, v in os.environ.items():
            env.insert(k, v)
        env.insert("NIXPKGS_ALLOW_UNFREE", "1")
        proc.setProcessEnvironment(env)
        proc.setProperty("dvilosStderr", "")
        proc.readyReadStandardError.connect(lambda p=proc: self._read_try_error(p))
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
        self._set_status(message)
        self._update_trial_progress()
        self._render_all()

    @staticmethod
    def _read_try_error(proc: QProcess) -> str:
        previous = proc.property("dvilosStderr") or ""
        data = bytes(proc.readAllStandardError()).decode("utf-8", errors="replace")
        output = (str(previous) + data)[-65536:]
        proc.setProperty("dvilosStderr", output)
        return output

    def _on_try_finished(self, proc: QProcess, attr: str, label: str, code: int) -> None:
        if self.active_trials.get(attr) is not proc:
            return
        offline = False
        if code == 0:
            message = tr("Trial of {label} closed.", label=label)
        else:
            output = self._read_try_error(proc).strip()
            offline = failure_is_offline(output)
            if offline:
                message = tr(OFFLINE_MESSAGE)
            else:
                err = output.splitlines()
                tail = err[-1] if err else tr("code {code}", code=code)
                message = tr("Trial of {label} finished ({tail}).", label=label, tail=tail)
        self._finish_trial(proc, attr, message)
        if offline:
            self._show_offline_dialog()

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

    def _clear_layout(self, layout: QLayout) -> None:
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

    def _select_category(self, category: str | None) -> None:
        self.selected_category = category
        self._render_categories()
        self._render_catalog_list()

    def _make_actions(
        self,
        *,
        name: str,
        installed: bool,
        job: StoreJob | None,
        try_attr: str | None,
        on_toggle,
    ) -> QHBoxLayout:
        actions = QHBoxLayout()
        actions.setSpacing(8)

        if try_attr and not installed and job is None:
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

        if job is not None:
            if job is self.active_job:
                text = tr("Installing…") if job.action == "install" else tr("Removing…")
            else:
                text = tr("Queued…")
            act_btn = QPushButton(text)
            act_btn.setObjectName("secondaryBtn")
            act_btn.setEnabled(False)
        elif installed:
            act_btn = QPushButton(tr("Remove"))
            act_btn.setObjectName("dangerBtn")
        else:
            act_btn = QPushButton(tr("Install"))
            act_btn.setObjectName("primaryBtn")

        if self.live_mode:
            act_btn.setEnabled(False)
            act_btn.setToolTip(tr("Not available in Live Mode. Install dvilOS to install applications."))
        elif not installed and job is None and try_attr and try_attr in self.active_trials:
            act_btn.setEnabled(False)
            act_btn.setToolTip(tr("Close the active trial before installing."))
        act_btn.clicked.connect(on_toggle)
        actions.addWidget(act_btn)

        return actions

    def _make_catalog_card(
        self,
        *,
        name: str,
        description: str,
        icon_name: str | None,
        category: str | None,
        installed: bool,
        job: StoreJob | None,
        try_attr: str | None,
        on_toggle,
    ) -> QFrame:
        card = QFrame()
        card.setObjectName("catalogCard")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        vl = QVBoxLayout(card)
        vl.setContentsMargins(16, 16, 16, 16)
        vl.setSpacing(0)

        top = QHBoxLayout()
        top.setSpacing(8)
        ico = QLabel()
        ico.setObjectName("catalogIcon")
        ico.setPixmap(resolve_icon(icon_name).pixmap(QSize(48, 48)))
        ico.setFixedSize(48, 48)
        ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top.addWidget(ico, 0, Qt.AlignmentFlag.AlignVCenter)
        top.addStretch(1)

        badge = None
        if job is not None:
            if job is self.active_job:
                if job.action == "install":
                    badge = QLabel(tr("Installing…"))
                    badge.setObjectName("badgePendingAdd")
                else:
                    badge = QLabel(tr("Removing…"))
                    badge.setObjectName("badgePendingRemove")
            else:
                badge = QLabel(tr("Queued…"))
                badge.setObjectName("badgePendingAdd")
        elif installed:
            badge = QLabel(tr("Installed"))
            badge.setObjectName("badgeInstalled")
        if badge is not None:
            top.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
        vl.addLayout(top)
        vl.addSpacing(12)

        name_lbl = QLabel(name)
        name_lbl.setObjectName("appName")
        name_lbl.setWordWrap(True)
        name_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        vl.addWidget(name_lbl)

        if category:
            vl.addSpacing(6)
            cat_row = QHBoxLayout()
            cat_row.setContentsMargins(0, 0, 0, 0)
            cat_lbl = QLabel(category)
            cat_lbl.setObjectName("catTag")
            cat_lbl.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
            cat_row.addWidget(cat_lbl)
            cat_row.addStretch(1)
            vl.addLayout(cat_row)

        vl.addSpacing(10)
        desc_lbl = QLabel(description)
        desc_lbl.setObjectName("mutedText")
        desc_lbl.setWordWrap(True)
        desc_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        vl.addWidget(desc_lbl)

        vl.addSpacing(16)
        vl.addStretch(1)

        actions = self._make_actions(
            name=name,
            installed=installed,
            job=job,
            try_attr=try_attr,
            on_toggle=on_toggle,
        )
        for i in range(actions.count()):
            btn = actions.itemAt(i).widget()
            if btn is not None:
                btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                actions.setStretch(i, 1)
        vl.addLayout(actions)
        return card

    def _compute_catalog_columns(self) -> int:
        if self.isVisible():
            width = self.catalog_scroll.viewport().width()
        else:
            width = self.width() - 40
        if width >= 900:
            return 4
        if width >= 660:
            return 3
        if width >= 440:
            return 2
        return 1

    def _sync_catalog_columns(self) -> None:
        if self._closing or not hasattr(self, "catalog_scroll"):
            return
        if self._compute_catalog_columns() != self._catalog_cols:
            bar = self.catalog_scroll.verticalScrollBar()
            value = bar.value()
            self._render_catalog_list()
            bar.setValue(value)

    def _sync_header(self) -> None:
        if not hasattr(self, "header_seg"):
            return
        widgets = [self.header_icon, self.header_title, self.header_seg, self.refresh_btn]
        if not self.search_input.isHidden():
            widgets.append(self.search_input)
        required = 40 + 8 + 12 * (len(widgets) - 1)
        for widget in widgets:
            if widget is self.search_input:
                required += widget.minimumWidth()
            else:
                required += max(widget.minimumSizeHint().width(), widget.sizeHint().width())
        compact = self.width() < required
        if compact == self._header_compact:
            return
        self._header_compact = compact
        if compact:
            self.header_layout.removeWidget(self.header_seg)
            self.header_compact_layout.addWidget(self.header_seg, 0, Qt.AlignmentFlag.AlignLeft)
        else:
            self.header_compact_layout.removeWidget(self.header_seg)
            self.header_layout.insertWidget(3, self.header_seg)
        self.header_seg.show()
        self.header_layout.invalidate()
        self.header_compact_layout.invalidate()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "catalog_scroll") and not self._closing:
            self._sync_header()
            QTimer.singleShot(0, self._sync_catalog_columns)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        QTimer.singleShot(0, self._sync_catalog_columns)

    def _make_card(
        self,
        *,
        name: str,
        description: str,
        icon_name: str | None,
        category: str | None,
        installed: bool,
        job: StoreJob | None,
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

        if installed:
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

        actions = self._make_actions(
            name=name,
            installed=installed,
            job=job,
            try_attr=try_attr,
            on_toggle=on_toggle,
        )
        hl.addLayout(actions)
        return card

    def _render_catalog_list(self) -> None:
        grid = self.catalog_list_layout
        self._clear_layout(grid)
        for row in range(grid.rowCount()):
            grid.setRowStretch(row, 0)
        cols = self._compute_catalog_columns()
        self._catalog_cols = cols
        for col in range(max(4, grid.columnCount())):
            grid.setColumnStretch(col, 1 if col < cols else 0)
            grid.setColumnMinimumWidth(col, 0)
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
            card = self._make_catalog_card(
                name=name,
                description=description,
                icon_name=app.get("icon"),
                category=category_label,
                installed=self._is_catalog_app_installed(app),
                job=self._find_job(self._catalog_aliases(app)),
                try_attr=app.get("tryAttr"),
                on_toggle=lambda _=False, a=app: self._toggle_catalog_app(a),
            )
            grid.addWidget(card, shown // cols, shown % cols)
            shown += 1

        if shown == 0:
            empty = QLabel(tr("No applications found matching this filter."))
            empty.setObjectName("mutedText")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(empty, 0, 0, 1, cols)

        # Reserve every column so partial and filtered rows keep the same card width.
        rows = max(1, (shown + cols - 1) // cols)
        for col in range(cols):
            grid.addItem(
                QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed),
                0, col,
            )
        grid.addItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding),
            rows, 0, 1, cols,
        )
        grid.setRowStretch(rows, 1)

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
                job=self._find_job(self._catalog_aliases(app)),
                try_attr=app.get("tryAttr"),
                on_toggle=lambda _=False, a=app: self._toggle_catalog_app(a),
            )
            self.installed_list_layout.addWidget(card)
            shown += 1

        for attr in sorted(self.extra_packages - catalog_attrs):
            if q and q not in attr.lower():
                continue
            card = self._make_card(
                name=attr,
                description=tr("Additional Nixpkgs package installed in extraPackages."),
                icon_name="package-x-generic",
                category="Nixpkgs",
                installed=True,
                job=self._find_job(self._nixpkgs_aliases(attr)),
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
            card = self._make_card(
                name=f"{attr}{ver}",
                description=item["description"],
                icon_name="package-x-generic",
                category="Nixpkgs",
                installed=installed,
                job=self._find_job(self._nixpkgs_aliases(attr)),
                try_attr=attr,
                on_toggle=lambda _=False, a=attr: self._toggle_nixpkgs_attr(a),
            )
            self.nix_list_layout.addWidget(card)
        self.nix_list_layout.addStretch(1)

    def _render_current_catalog_views(self) -> None:
        self._render_catalog_list()
        self._render_installed_list()

    def _render_all(self) -> None:
        scrolls = [
            (area.verticalScrollBar(), area.verticalScrollBar().value())
            for area in (self.catalog_scroll, self.installed_scroll, self.updates_scroll, self.nix_scroll)
        ]
        self._render_categories()
        self._render_catalog_list()
        self._render_installed_list()
        self._render_updates_list()
        self._render_nixpkgs_list()
        for bar, value in scrolls:
            bar.setValue(value)


    def _installed_updatable_apps(self) -> list[dict[str, Any]]:
        apps: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        catalog_attrs: set[str] = set()

        for app in self.catalog_apps:
            if app.get("attr"):
                catalog_attrs.add(str(app["attr"]))
            if not self._is_catalog_app_installed(app):
                continue
            mod = app.get("moduleId")
            attr = app.get("attr")
            app_type = app.get("type", "nixpkgs")
            key = f"module:{mod}" if app_type == "module" and mod else (f"package:{attr}" if attr else None)
            if not key or key in seen_keys:
                continue
            nix_attr = attr_for_app_key(key)
            if not nix_attr:
                continue
            seen_keys.add(key)
            apps.append({
                "key": key,
                "name": resolve_text(app.get("name", app.get("id", "")), detect_locale()),
                "attr": nix_attr,
                "icon": app.get("icon"),
            })

        for attr in sorted(self.extra_packages - catalog_attrs):
            key = f"package:{attr}"
            if key in seen_keys:
                continue
            nix_attr = attr_for_app_key(key)
            if not nix_attr:
                continue
            seen_keys.add(key)
            apps.append({
                "key": key,
                "name": attr,
                "attr": nix_attr,
                "icon": "package-x-generic",
            })
        return apps

    def _update_tab_badge(self) -> None:
        if self.updates_available_count > 0:
            self.btn_tab_updates.setText(tr("Updates ({count})", count=self.updates_available_count))
        else:
            self.btn_tab_updates.setText(tr("Updates"))

    def check_for_updates(self, silent: bool = False) -> None:
        if self.update_check_thread is not None:
            return
        if not has_internet_connection():
            if not silent:
                self._show_offline_dialog()
            self.updates_status_lbl.setText(tr(OFFLINE_MESSAGE))
            return
        installed = self._installed_updatable_apps()
        if not installed:
            self.updates_checked = True
            self.update_rows = []
            self.updates_available_count = 0
            self._update_tab_badge()
            self.updates_status_lbl.setText(tr("No updatable applications installed."))
            self._render_updates_list()
            return
        self.check_updates_btn.setEnabled(False)
        self.update_all_btn.setEnabled(False)
        self.updates_progress.show()
        self.updates_status_lbl.setText(tr("Checking for updates…"))
        thread = UpdateCheckThread(installed, self.apps_pins, self.base_nixpkgs_pin)
        thread.done.connect(self._on_updates_checked)
        thread.failed.connect(lambda err, s=silent: self._on_updates_failed(err, s))
        self.update_check_thread = thread
        thread.start()

    def _on_updates_checked(self, data: dict[str, Any]) -> None:
        self.update_check_thread = None
        self.updates_progress.hide()
        self.check_updates_btn.setEnabled(True)
        self.updates_checked = True
        self.latest_nixpkgs_pin = data.get("latestPin")
        self.latest_versions = data.get("latestVersions") or {}
        self.update_rows = data.get("rows") or []
        self.updates_available_count = int(data.get("availableCount") or 0)
        self._update_tab_badge()
        if self.updates_available_count == 0:
            self.updates_status_lbl.setText(tr("All applications are up to date."))
        elif self.updates_available_count == 1:
            self.updates_status_lbl.setText(tr("1 update available."))
        else:
            self.updates_status_lbl.setText(tr("{count} updates available.", count=self.updates_available_count))
        self._render_updates_list()

    def _on_updates_failed(self, err: str, silent: bool) -> None:
        self.update_check_thread = None
        self.updates_progress.hide()
        self.check_updates_btn.setEnabled(True)
        if failure_is_offline(err):
            self.updates_status_lbl.setText(tr(OFFLINE_MESSAGE))
            if not silent:
                self._show_offline_dialog()
        else:
            self.updates_status_lbl.setText(tr("Could not check for updates: {err}", err=err))

    def _sync_update_rows_after_change(self, action: str) -> None:
        if not self.update_rows:
            return
        holds = self.apps_pins.get("holds") or {}
        installed_keys = {a["key"] for a in self._installed_updatable_apps()}
        new_rows: list[dict[str, Any]] = []
        avail = 0
        for row in self.update_rows:
            key = row["key"]
            if key not in installed_keys:
                continue
            eff_pin, hold = effective_pin_for(self.apps_pins, key, self.base_nixpkgs_pin)
            row = dict(row)
            row["currentPin"] = eff_pin
            row["hold"] = hold
            if eff_pin and self.latest_nixpkgs_pin and eff_pin["rev"] == self.latest_nixpkgs_pin["rev"]:
                row["currentVersion"] = row["latestVersion"] or row["currentVersion"]
            elif hold and hold.get("version"):
                row["currentVersion"] = hold["version"]
            row["hasUpdate"] = bool(
                row["currentVersion"]
                and row["latestVersion"]
                and row["currentVersion"] != row["latestVersion"]
            )
            if row["hasUpdate"] and not hold:
                avail += 1
            new_rows.append(row)
        self.update_rows = new_rows
        self.updates_available_count = avail
        self._update_tab_badge()
        if self.updates_checked:
            if avail == 0:
                self.updates_status_lbl.setText(tr("All applications are up to date."))
            elif avail == 1:
                self.updates_status_lbl.setText(tr("1 update available."))
            else:
                self.updates_status_lbl.setText(tr("{count} updates available.", count=avail))
        try:
            UPDATES_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            UPDATES_CACHE_FILE.write_text(
                json.dumps(
                    {
                        "availableCount": avail,
                        "checkedAt": now_iso(),
                        "latestRev": (self.latest_nixpkgs_pin or {}).get("rev", ""),
                        "apps": [
                            {
                                "key": r["key"],
                                "name": r["name"],
                                "currentVersion": r["currentVersion"],
                                "latestVersion": r["latestVersion"],
                            }
                            for r in new_rows
                            if r["hasUpdate"] and not r["hold"]
                        ],
                    },
                    indent=2,
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        except OSError:
            pass
        if action in ("import", "choose_version"):
            self.updates_checked = False

    def _show_auto_hold_dialog(self, lines: list[str]) -> None:
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setWindowTitle(tr("dvilOS Store"))
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText("\n".join(lines))
        dialog.setInformativeText(tr("Other applications were updated successfully."))
        dialog.setStandardButtons(QMessageBox.StandardButton.Ok)
        dialog.exec()
        dialog.deleteLater()

    def _request_update_all(self) -> None:
        if self.live_mode or self._closing or self._confirming or self.active_job is not None:
            return
        if not is_valid_pin(self.latest_nixpkgs_pin):
            return
        if not self._require_network():
            return
        updatable = [
            r for r in self.update_rows
            if r["hasUpdate"] and (not r["hold"] or r["hold"].get("reason") == "auto")
        ]
        if not updatable:
            return
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Question)
        dialog.setWindowTitle(tr("Update all applications?"))
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(tr("Update all applications?"))
        dialog.setInformativeText(
            tr(
                "Update {count} application(s) to the latest Nixpkgs commit? Held applications will stay on their current version.",
                count=len(updatable),
            )
        )
        confirm_btn = dialog.addButton(tr("Update all"), QMessageBox.ButtonRole.AcceptRole)
        cancel_btn = dialog.addButton(tr("Cancel"), QMessageBox.ButtonRole.RejectRole)
        dialog.setDefaultButton(confirm_btn)
        dialog.setEscapeButton(cancel_btn)
        self._confirming = True
        try:
            dialog.exec()
            confirmed = dialog.clickedButton() is confirm_btn
        finally:
            self._confirming = False
            dialog.deleteLater()
        if not confirmed or self.live_mode or self._closing:
            return

        # Record current pin in history before moving forward, and also record the new pin
        candidates = []
        current_versions: dict[str, str] = {}
        for r in self.update_rows:
            if r["currentVersion"]:
                current_versions[r["key"]] = r["currentVersion"]
            hold = r.get("hold")
            if hold and hold.get("reason") == "manual":
                continue
            prev_pin = r.get("currentPin") or self.base_nixpkgs_pin
            if is_valid_pin(prev_pin):
                candidates.append({
                    "key": r["key"],
                    "name": r["name"],
                    "attr": r["attr"],
                    "prevPin": prev_pin,
                    "prevVersion": r.get("currentVersion") or "",
                })

        # Ensure the previous default nixpkgs commit is also preserved in history
        prev_default = self.apps_pins.get("nixpkgs") or self.base_nixpkgs_pin
        pins_copy = json.loads(json.dumps(self.apps_pins))
        if is_valid_pin(prev_default):
            from dvilos_store_pins import record_history_entry
            record_history_entry(pins_copy, prev_default["rev"], prev_default["sha256"], current_versions)

        plan = self._empty_plan()
        plan["pinsUpdate"] = {
            "setNixpkgs": self.latest_nixpkgs_pin,
            "clearAutoHolds": True,
            "recordHistory": {
                "rev": self.latest_nixpkgs_pin["rev"],
                "sha256": self.latest_nixpkgs_pin["sha256"],
                "date": now_iso(),
                "versions": self.latest_versions,
            },
            "autoHoldOnFailure": True,
            "autoHoldCandidates": candidates,
        }
        # Preserve previous history entry too if this is the first update
        if is_valid_pin(prev_default) and not any(
            h.get("rev") == prev_default["rev"] for h in (self.apps_pins.get("history") or [])
        ):
            # Seed history with prev_default before adding latest
            pins_copy["nixpkgs"] = self.latest_nixpkgs_pin
            # Clear auto holds in pins_copy
            for k in [k for k, v in list(pins_copy.get("holds", {}).items()) if v.get("reason") == "auto"]:
                pins_copy["holds"].pop(k, None)
            from dvilos_store_pins import record_history_entry
            record_history_entry(
                pins_copy,
                self.latest_nixpkgs_pin["rev"],
                self.latest_nixpkgs_pin["sha256"],
                self.latest_versions,
            )
            plan["pinsUpdate"] = {
                "replacePins": pins_copy,
                "setNixpkgs": self.latest_nixpkgs_pin,
                "autoHoldOnFailure": True,
                "autoHoldCandidates": candidates,
            }

        job = StoreJob("updates:all", tr("Updates"), "update_all", plan, {"updates:all"})
        self._enqueue_job(job)

    def _toggle_hold_app(self, row: dict[str, Any]) -> None:
        if self.live_mode or self._closing or self.active_job is not None:
            return
        key = row["key"]
        name = row["name"]
        hold = row.get("hold")
        eff_pin = row.get("currentPin") or self.apps_pins.get("nixpkgs") or self.base_nixpkgs_pin
        if not is_valid_pin(eff_pin):
            return

        plan = self._empty_plan()
        if hold:
            # Releasing hold: rebuild only if held rev differs from current default nixpkgs rev
            default_pin = self.apps_pins.get("nixpkgs") or self.base_nixpkgs_pin
            same_rev = bool(default_pin and hold["rev"] == default_pin["rev"])
            if not same_rev and not self._require_network():
                return
            plan["pinsUpdate"] = {"removeHolds": [key]}
            plan["skipRebuild"] = same_rev
            job = StoreJob(f"unhold:{key}", name, "unhold", plan, {key, f"unhold:{key}"})
        else:
            cur_ver = row.get("currentVersion") or ""
            plan["_metaVersion"] = cur_ver or eff_pin["rev"][:8]
            plan["pinsUpdate"] = {
                "setHolds": {
                    key: {
                        "rev": eff_pin["rev"],
                        "sha256": eff_pin["sha256"],
                        "reason": "manual",
                        "pinnedAt": now_iso(),
                        "version": cur_ver,
                    }
                },
                "recordHistory": {
                    "rev": eff_pin["rev"],
                    "sha256": eff_pin["sha256"],
                    "date": now_iso(),
                    "versions": {key: cur_ver} if cur_ver else {},
                },
            }
            # App is already running on eff_pin, so holding it requires no rebuild!
            plan["skipRebuild"] = True
            job = StoreJob(f"hold:{key}", name, "hold", plan, {key, f"hold:{key}"})
        self._enqueue_job(job)

    def _choose_version_for_app(self, row: dict[str, Any]) -> None:
        if self.live_mode or self._closing or self.active_job is not None:
            return
        key = row["key"]
        name = row["name"]
        hold = row.get("hold")
        if not hold:
            return

        entries: list[dict[str, Any]] = []
        seen_revs: set[str] = set()

        def add_entry(pin: dict[str, str] | None, date_str: str = "", versions: dict[str, str] | None = None, label: str = "") -> None:
            if not is_valid_pin(pin) or pin["rev"] in seen_revs:
                return
            seen_revs.add(pin["rev"])
            entries.append({
                "rev": pin["rev"],
                "sha256": pin["sha256"],
                "date": date_str,
                "versions": versions or {},
                "label": label,
            })

        if is_valid_pin(self.latest_nixpkgs_pin):
            add_entry(
                self.latest_nixpkgs_pin,
                now_iso(),
                {key: row.get("latestVersion") or ""} if row.get("latestVersion") else {},
                tr("Latest available"),
            )
        for h in self.apps_pins.get("history") or []:
            add_entry(h, str(h.get("date") or ""), h.get("versions") or {})
        if is_valid_pin(self.apps_pins.get("nixpkgs")):
            add_entry(self.apps_pins["nixpkgs"], "", {})
        if is_valid_pin(self.base_nixpkgs_pin):
            add_entry(self.base_nixpkgs_pin, "", {}, "dvilOS base")

        if not entries:
            QMessageBox.information(self, tr("Choose version for {name}", name=name), tr("No previous commits recorded in history yet."))
            return

        dlg = ChooseVersionDialog(name, key, hold["rev"], entries, self)
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.selected_entry:
            dlg.deleteLater()
            return
        chosen = dlg.selected_entry
        dlg.deleteLater()
        if chosen["rev"] == hold["rev"]:
            return
        if not self._require_network():
            return

        chosen_ver = (chosen.get("versions") or {}).get(key) or ""
        plan = self._empty_plan()
        plan["pinsUpdate"] = {
            "setHolds": {
                key: {
                    "rev": chosen["rev"],
                    "sha256": chosen["sha256"],
                    "reason": "manual",
                    "pinnedAt": now_iso(),
                    "version": chosen_ver,
                }
            },
            "recordHistory": {
                "rev": chosen["rev"],
                "sha256": chosen["sha256"],
                "date": chosen.get("date") or now_iso(),
                "versions": {key: chosen_ver} if chosen_ver else {},
            },
        }
        job = StoreJob(f"version:{key}", name, "choose_version", plan, {key, f"version:{key}"})
        self._enqueue_job(job)

    def _export_apps(self) -> None:
        default_path = str(Path.home() / "dvilos-apps.json")
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            tr("Export installed applications"),
            default_path,
            tr("dvilOS Apps (*.json)"),
        )
        if not file_path:
            return
        try:
            pins_export = json.loads(json.dumps(self.apps_pins))
            if not is_valid_pin(pins_export.get("nixpkgs")) and is_valid_pin(self.base_nixpkgs_pin):
                pins_export["nixpkgs"] = dict(self.base_nixpkgs_pin)
            dvilos_ver = ""
            ver_file = Path("/etc/dvilos-version")
            if ver_file.exists():
                dvilos_ver = ver_file.read_text(encoding="utf-8").strip()
            payload = {
                "format": "dvilos-apps-export",
                "version": 1,
                "exportedAt": now_iso(),
                "dvilosVersion": dvilos_ver,
                "selectedApps": sorted(self.active_modules),
                "extraPackages": sorted(self.extra_packages),
                "pins": pins_export,
            }
            Path(file_path).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            self._set_status(tr("Applications exported to {path}.", path=file_path))
        except Exception as exc:
            QMessageBox.warning(self, tr("dvilOS Store"), tr("Could not export applications: {err}", err=str(exc)))

    def _import_apps(self) -> None:
        if self.live_mode or self._closing or self._confirming or self.active_job is not None:
            return
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Import applications"),
            str(Path.home()),
            tr("dvilOS Apps (*.json)"),
        )
        if not file_path:
            return
        try:
            raw = json.loads(Path(file_path).read_text(encoding="utf-8"))
            if not isinstance(raw, dict) or raw.get("format") != "dvilos-apps-export":
                raise ValueError("Missing dvilos-apps-export format header.")
            sel = raw.get("selectedApps", [])
            extra = raw.get("extraPackages", [])
            if not isinstance(sel, list) or not isinstance(extra, list):
                raise ValueError("selectedApps and extraPackages must be lists.")
            pins = validate_pins_data(raw.get("pins") or {})
        except Exception as exc:
            QMessageBox.warning(self, tr("dvilOS Store"), tr("Invalid export file: {err}", err=str(exc)))
            return

        if not self._require_network():
            return

        app_count = len(sel) + len(extra)
        hold_count = len(pins.get("holds") or {})
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Question)
        dialog.setWindowTitle(tr("Import applications?"))
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(tr("Import applications?"))
        dialog.setInformativeText(
            tr(
                "This will replace your installed Store applications ({apps} apps, {holds} held) and rebuild the system.",
                apps=app_count,
                holds=hold_count,
            )
        )
        confirm_btn = dialog.addButton(tr("Import"), QMessageBox.ButtonRole.AcceptRole)
        cancel_btn = dialog.addButton(tr("Cancel"), QMessageBox.ButtonRole.RejectRole)
        dialog.setDefaultButton(cancel_btn)
        dialog.setEscapeButton(cancel_btn)
        self._confirming = True
        try:
            dialog.exec()
            confirmed = dialog.clickedButton() is confirm_btn
        finally:
            self._confirming = False
            dialog.deleteLater()
        if not confirmed or self.live_mode or self._closing:
            return

        plan = self._empty_plan()
        plan["replaceSelection"] = {
            "selectedApps": [str(x) for x in sel],
            "extraPackages": [str(x) for x in extra],
        }
        plan["pinsUpdate"] = {"replacePins": pins}
        job = StoreJob("import:apps", tr("Import"), "import", plan, {"import:apps"})
        self._enqueue_job(job)

    def _render_updates_list(self) -> None:
        # Update installed tab pin indicator
        eff_default = self.apps_pins.get("nixpkgs") or self.base_nixpkgs_pin
        if is_valid_pin(eff_default):
            self.installed_pin_lbl.setText(tr("Apps pin: {rev}", rev=eff_default["rev"][:8]))
        else:
            self.installed_pin_lbl.setText("")

        self._clear_layout(self.updates_list_layout)
        has_auto_held = any(
            (r.get("hold") or {}).get("reason") == "auto" and r.get("hasUpdate")
            for r in self.update_rows
        )
        can_update_all = (
            not self.live_mode
            and self.active_job is None
            and self.update_check_thread is None
            and is_valid_pin(self.latest_nixpkgs_pin)
            and (self.updates_available_count > 0 or has_auto_held)
        )
        self.update_all_btn.setEnabled(can_update_all)
        self.import_apps_btn.setEnabled(not self.live_mode and self.active_job is None)

        rows = self.update_rows
        if not rows and not self.updates_checked:
            # Show installed apps with their current hold status even before checking online
            installed = self._installed_updatable_apps()
            rows = []
            for app in installed:
                eff_pin, hold = effective_pin_for(self.apps_pins, app["key"], self.base_nixpkgs_pin)
                rows.append({
                    "key": app["key"],
                    "name": app["name"],
                    "attr": app["attr"],
                    "icon": app.get("icon"),
                    "currentVersion": (hold.get("version") if hold else "") or "",
                    "latestVersion": "",
                    "currentPin": eff_pin,
                    "hold": hold,
                    "hasUpdate": False,
                })

        if not rows:
            empty = QLabel(tr("No updatable applications installed."))
            empty.setObjectName("mutedText")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.updates_list_layout.addWidget(empty)
            self.updates_list_layout.addStretch(1)
            return

        # Sort: updatable (unheld) first, then held with update, then held, then up-to-date
        def sort_key(r: dict[str, Any]) -> tuple[int, str]:
            hold = r.get("hold")
            if r.get("hasUpdate") and not hold:
                bucket = 0
            elif r.get("hasUpdate") and hold:
                bucket = 1
            elif hold:
                bucket = 2
            else:
                bucket = 3
            return (bucket, r["name"].lower())

        busy = self.active_job is not None
        for row in sorted(rows, key=sort_key):
            card = QFrame()
            card.setObjectName("card")
            cl = QHBoxLayout(card)
            cl.setContentsMargins(14, 12, 14, 12)
            cl.setSpacing(12)

            ic = QLabel()
            ic.setPixmap(resolve_icon(row.get("icon")).pixmap(QSize(36, 36)))
            ic.setFixedSize(40, 40)
            ic.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cl.addWidget(ic)

            info = QVBoxLayout()
            info.setSpacing(3)
            top_row = QHBoxLayout()
            top_row.setSpacing(8)
            name_lbl = QLabel(row["name"])
            name_lbl.setObjectName("cardTitle")
            name_lbl.setTextFormat(Qt.TextFormat.PlainText)
            top_row.addWidget(name_lbl)

            hold = row.get("hold")
            if hold:
                badge = QLabel(tr("Auto-held") if hold.get("reason") == "auto" else tr("Held"))
                badge.setObjectName("installedBadge")
                top_row.addWidget(badge)
            top_row.addStretch(1)
            info.addLayout(top_row)

            cur = row.get("currentVersion") or ""
            lat = row.get("latestVersion") or ""
            if hold and row.get("hasUpdate") and cur and lat:
                subtitle = tr("{current} (held, {available} available)", current=cur, available=lat)
            elif hold and cur:
                subtitle = tr("{current} (held)", current=cur)
            elif hold and row.get("currentPin"):
                subtitle = tr("{current} (held)", current=row["currentPin"]["rev"][:8])
            elif row.get("hasUpdate") and cur and lat:
                subtitle = tr("{current} → {available}", current=cur, available=lat)
            elif cur:
                subtitle = tr("{current} — Up to date", current=cur)
            elif row.get("currentPin"):
                subtitle = tr("Commit {rev}", rev=row["currentPin"]["rev"][:8])
            else:
                subtitle = ""

            sub_lbl = QLabel(subtitle)
            sub_lbl.setObjectName("cardDesc")
            sub_lbl.setTextFormat(Qt.TextFormat.PlainText)
            info.addWidget(sub_lbl)
            cl.addLayout(info, 1)

            actions = QHBoxLayout()
            actions.setSpacing(8)

            if hold:
                choose_btn = QPushButton(tr("Choose version"))
                choose_btn.setObjectName("secondaryBtn")
                choose_btn.setEnabled(not self.live_mode and not busy)
                choose_btn.clicked.connect(lambda _=False, r=row: self._choose_version_for_app(r))
                actions.addWidget(choose_btn)

            hold_btn = QPushButton(tr("Release hold") if hold else tr("Keep this version"))
            hold_btn.setObjectName("secondaryBtn")
            hold_btn.setEnabled(not self.live_mode and not busy)
            hold_btn.clicked.connect(lambda _=False, r=row: self._toggle_hold_app(r))
            actions.addWidget(hold_btn)

            cl.addLayout(actions)
            self.updates_list_layout.addWidget(card)

        self.updates_list_layout.addStretch(1)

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

        if not has_internet_connection():
            self.nix_progress.hide()
            self.nix_status_lbl.setText(tr(OFFLINE_MESSAGE))
            self._show_offline_dialog()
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
        if err == OFFLINE_MESSAGE:
            self.nix_status_lbl.setText(tr(OFFLINE_MESSAGE))
            self._show_offline_dialog()
        else:
            self.nix_status_lbl.setText(tr("Error searching Nixpkgs: {err}", err=err))

    def closeEvent(self, event) -> None:
        if self.active_job is not None or self.job_queue:
            # Do not interrupt a privileged rebuild or silently discard confirmed jobs.
            QMessageBox.information(
                self,
                tr("dvilOS Store"),
                tr("Wait for the current and queued application changes to finish before closing dvilOS Store."),
            )
            event.ignore()
            return
        if self.log_dialog is not None:
            self.log_dialog.close()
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

def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("dvilOS Store")
    app.setDesktopFileName("org.dvilos.store")
    win = StoreWindow()
    if "--updates" in sys.argv[1:]:
        win.btn_tab_updates.setChecked(True)
        win._on_tab_changed(2)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
