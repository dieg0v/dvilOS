#!/usr/bin/env python3
"""dvilOS Store — Minimal native Qt6 application store for dvilOS."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QProcess, QSize, Qt, QThread, pyqtSignal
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
ATTR_RE = re.compile(r"^[A-Za-z0-9_+'-]+(\.[A-Za-z0-9_+'-]+)*$")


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
                raise ValueError("Formato de catalog.json no válido")
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            CACHE_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            self.loaded.emit(data, "Catálogo actualizado desde GitHub")
        except Exception as exc:
            self.failed.emit(str(exc))


class NixSearchThread(QThread):
    finished_search = pyqtSignal(list, str)
    failed_search = pyqtSignal(str)

    def __init__(self, query: str) -> None:
        super().__init__()
        self.query = query.strip()

    def run(self) -> None:
        try:
            env = os.environ.copy()
            env["NIXPKGS_ALLOW_UNFREE"] = "1"
            proc = subprocess.run(
                ["nix", "search", "nixpkgs", self.query, "--json"],
                capture_output=True,
                text=True,
                env=env,
                timeout=60,
            )
            if proc.returncode != 0:
                msg = proc.stderr.strip() or "No se pudo completar la búsqueda en Nixpkgs."
                self.failed_search.emit(msg)
                return
            raw = json.loads(proc.stdout or "{}")
            results: list[dict[str, str]] = []
            for full_key, info in raw.items():
                parts = full_key.split(".")
                if len(parts) >= 3 and parts[0] == "legacyPackages":
                    attr = ".".join(parts[2:])
                else:
                    attr = full_key
                if not ATTR_RE.match(attr):
                    continue
                results.append(
                    {
                        "attr": attr,
                        "name": str(info.get("pname") or attr),
                        "version": str(info.get("version") or ""),
                        "description": str(info.get("description") or "Sin descripción"),
                    }
                )
            results.sort(key=lambda r: (0 if r["attr"] == self.query else 1, len(r["attr"]), r["attr"]))
            self.finished_search.emit(results[:50], self.query)
        except subprocess.TimeoutExpired:
            self.failed_search.emit("La búsqueda en Nixpkgs ha superado el tiempo de espera.")
        except Exception as exc:
            self.failed_search.emit(str(exc))


class ApplyDialog(QDialog):
    succeeded = pyqtSignal()

    def __init__(self, plan: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Aplicando cambios en dvilOS")
        self.resize(680, 440)
        self.setModal(True)

        self._plan_file = tempfile.NamedTemporaryFile(
            mode="w",
            prefix="dvilos-store-plan-",
            suffix=".json",
            delete=False,
            encoding="utf-8",
        )
        json.dump(plan, self._plan_file, indent=2)
        self._plan_file.close()
        os.chmod(self._plan_file.name, 0o644)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        self.status_label = QLabel("Solicitando autorización y preparando nixos-rebuild…")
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
        self.close_btn = QPushButton("Cerrar")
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
                self.status_label.setText("Reconstruyendo el sistema con nixos-rebuild…")

    def _cleanup_plan(self) -> None:
        try:
            os.unlink(self._plan_file.name)
        except OSError:
            pass

    def _on_error(self, _err: QProcess.ProcessError) -> None:
        self._cleanup_plan()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.status_label.setText("No se pudo iniciar pkexec / dvilos-store-apply.")
        self.close_btn.setEnabled(True)

    def _on_finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        self._cleanup_plan()
        self.progress.setRange(0, 1)
        if exit_code == 0:
            self.progress.setValue(1)
            self.status_label.setText("Cambios aplicados correctamente.")
            self.succeeded.emit()
        elif exit_code in (126, 127):
            self.progress.setValue(0)
            self.status_label.setText("Autorización cancelada por el usuario.")
        else:
            self.progress.setValue(0)
            self.status_label.setText(f"Error al aplicar cambios (código {exit_code}). Se restauró la configuración anterior.")
        self.close_btn.setEnabled(True)


class StoreWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("dvilOS Store")
        self.setWindowIcon(resolve_icon("system-software-install"))
        self.resize(980, 680)
        self.setMinimumSize(760, 520)

        self.live_mode = is_live_mode()
        self.catalog_apps: list[dict[str, Any]] = []
        self.active_modules: set[str] = set()
        self.extra_packages: set[str] = set()
        self.selected_category: str = "Todas"
        self.nixpkgs_results: list[dict[str, str]] = []

        self.pending_add_modules: set[str] = set()
        self.pending_remove_modules: set[str] = set()
        self.pending_add_packages: set[str] = set()
        self.pending_remove_packages: set[str] = set()

        self.fetch_thread: CatalogFetchThread | None = None
        self.search_thread: NixSearchThread | None = None
        self.try_processes: list[QProcess] = []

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

        self.btn_tab_catalog = QPushButton("Catálogo")
        self.btn_tab_installed = QPushButton("Instaladas")
        self.btn_tab_nixpkgs = QPushButton("Nixpkgs (avanzado)")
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
        self.search_input.setPlaceholderText("Filtrar aplicaciones…")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setFixedWidth(230)
        self.search_input.textChanged.connect(self._render_current_catalog_views)
        hl.addWidget(self.search_input)

        self.refresh_btn = QPushButton("Actualizar")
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
                "Modo Live: los cambios viven solo en memoria RAM y se borran al reiniciar. "
                "Puedes usar Probar para trastear apps; instala dvilOS para instalarlas de forma permanente."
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
        self.nix_query_input.setPlaceholderText("Buscar paquete en Nixpkgs (ej. obsidian, gimp, audacity, blender)…")
        self.nix_query_input.returnPressed.connect(self._start_nix_search)
        nix_top.addWidget(self.nix_query_input, 1)

        self.nix_search_btn = QPushButton("Buscar")
        self.nix_search_btn.setObjectName("primaryBtn")
        self.nix_search_btn.clicked.connect(self._start_nix_search)
        nix_top.addWidget(self.nix_search_btn)
        p2l.addLayout(nix_top)

        self.nix_status_lbl = QLabel(
            "Busca cualquier paquete de Nixpkgs para probarlo al momento o añadirlo a extraPackages."
        )
        self.nix_status_lbl.setObjectName("mutedText")
        p2l.addWidget(self.nix_status_lbl)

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

        self.discard_btn = QPushButton("Descartar")
        self.discard_btn.setObjectName("secondaryBtn")
        self.discard_btn.clicked.connect(self._discard_pending)
        bbl.addWidget(self.discard_btn)

        self.apply_btn = QPushButton("Aplicar cambios")
        self.apply_btn.setObjectName("primaryBtn")
        self.apply_btn.clicked.connect(self._apply_changes)
        bbl.addWidget(self.apply_btn)

        self.batch_bar.setVisible(False)
        main.addWidget(self.batch_bar)

        footer = QFrame()
        footer.setObjectName("footerBar")
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(20, 6, 20, 6)
        self.footer_lbl = QLabel("Listo")
        self.footer_lbl.setObjectName("mutedText")
        fl.addWidget(self.footer_lbl)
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
        for path in (CACHE_FILE, fallback_catalog_path()):
            if path.exists():
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    if isinstance(data, dict) and isinstance(data.get("apps"), list):
                        self.catalog_apps = data["apps"]
                        self.footer_lbl.setText(f"Catálogo local cargado ({len(self.catalog_apps)} aplicaciones)")
                        return
                except Exception:
                    continue
        self.catalog_apps = []

    def _reload_installed(self) -> None:
        self.active_modules, self.extra_packages = load_installed_state()

    def refresh_catalog(self, silent: bool = False) -> None:
        if self.fetch_thread and self.fetch_thread.isRunning():
            return
        self.refresh_btn.setEnabled(False)
        if not silent:
            self.footer_lbl.setText("Actualizando catálogo desde GitHub…")
        self.fetch_thread = CatalogFetchThread()
        self.fetch_thread.loaded.connect(self._on_catalog_loaded)
        self.fetch_thread.failed.connect(lambda err: self._on_catalog_failed(err, silent))
        self.fetch_thread.start()

    def _on_catalog_loaded(self, data: dict[str, Any], msg: str) -> None:
        self.refresh_btn.setEnabled(True)
        self.catalog_apps = data.get("apps", [])
        self.footer_lbl.setText(f"{msg} ({len(self.catalog_apps)} aplicaciones)")
        self._render_all()

    def _on_catalog_failed(self, err: str, silent: bool) -> None:
        self.refresh_btn.setEnabled(True)
        if silent:
            self.footer_lbl.setText(f"Sin conexión a GitHub; usando catálogo local ({len(self.catalog_apps)} aplicaciones)")
        else:
            self.footer_lbl.setText(f"No se pudo actualizar el catálogo ({err}); usando copia local.")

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

    def _try_package(self, attr: str, label: str) -> None:
        if not attr or not ATTR_RE.match(attr):
            return
        self.footer_lbl.setText(f"Abriendo prueba de {label} (nix run nixpkgs#{attr})…")
        proc = QProcess(self)
        env = proc.processEnvironment()
        for k, v in os.environ.items():
            env.insert(k, v)
        env.insert("NIXPKGS_ALLOW_UNFREE", "1")
        proc.setProcessEnvironment(env)
        proc.finished.connect(lambda code, _st, p=proc, name=label: self._on_try_finished(p, name, code))
        proc.start("nix", ["run", "--impure", f"nixpkgs#{attr}"])
        self.try_processes.append(proc)

    def _on_try_finished(self, proc: QProcess, label: str, code: int) -> None:
        if proc in self.try_processes:
            self.try_processes.remove(proc)
        if code == 0:
            self.footer_lbl.setText(f"Prueba de {label} cerrada.")
        else:
            err = bytes(proc.readAllStandardError()).decode("utf-8", errors="replace").strip().splitlines()
            tail = err[-1] if err else f"código {code}"
            self.footer_lbl.setText(f"Prueba de {label} finalizada ({tail}).")

    def _clear_layout(self, layout: QVBoxLayout | QHBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _render_categories(self) -> None:
        self._clear_layout(self.cat_bar_layout)
        cats: list[str] = ["Todas"]
        for app in self.catalog_apps:
            c = str(app.get("category") or "Otras")
            if c not in cats:
                cats.append(c)
        if self.selected_category not in cats:
            self.selected_category = "Todas"

        for c in cats:
            btn = QPushButton(c)
            btn.setObjectName("catPill")
            btn.setCheckable(True)
            btn.setChecked(c == self.selected_category)
            btn.clicked.connect(lambda _chk, cat=c: self._select_category(cat))
            self.cat_bar_layout.addWidget(btn)
        self.cat_bar_layout.addStretch(1)

    def _select_category(self, category: str) -> None:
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
            b = QLabel("Pendiente de instalar")
            b.setObjectName("badgePendingAdd")
            top_row.addWidget(b)
        elif pending == "remove":
            b = QLabel("Pendiente de quitar")
            b.setObjectName("badgePendingRemove")
            top_row.addWidget(b)
        elif installed:
            b = QLabel("Instalada")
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

        if try_attr:
            try_btn = QPushButton("Probar")
            try_btn.setObjectName("secondaryBtn")
            try_btn.setToolTip(f"Probar sin instalar (nix run nixpkgs#{try_attr})")
            try_btn.clicked.connect(lambda _=False, a=try_attr, n=name: self._try_package(a, n))
            actions.addWidget(try_btn)

        if pending is not None:
            act_btn = QPushButton("Cancelar")
            act_btn.setObjectName("secondaryBtn")
        elif installed:
            act_btn = QPushButton("Quitar")
            act_btn.setObjectName("dangerBtn")
        else:
            act_btn = QPushButton("Instalar")
            act_btn.setObjectName("primaryBtn")

        if self.live_mode:
            act_btn.setEnabled(False)
            act_btn.setToolTip("No disponible en modo Live. Instala dvilOS para instalar aplicaciones.")
        act_btn.clicked.connect(on_toggle)
        actions.addWidget(act_btn)

        hl.addLayout(actions)
        return card

    def _render_catalog_list(self) -> None:
        self._clear_layout(self.catalog_list_layout)
        q = self.search_input.text().strip().lower()
        shown = 0
        for app in self.catalog_apps:
            cat = str(app.get("category") or "Otras")
            if self.selected_category != "Todas" and cat != self.selected_category:
                continue
            haystack = f"{app.get('name', '')} {app.get('description', '')} {cat} {app.get('id', '')}".lower()
            if q and q not in haystack:
                continue
            card = self._make_card(
                name=str(app.get("name", app.get("id", ""))),
                description=str(app.get("description", "")),
                icon_name=app.get("icon"),
                category=cat,
                installed=self._is_catalog_app_installed(app),
                pending=self._catalog_app_pending_state(app),
                try_attr=app.get("tryAttr"),
                on_toggle=lambda _=False, a=app: self._toggle_catalog_app(a),
            )
            self.catalog_list_layout.addWidget(card)
            shown += 1

        if shown == 0:
            empty = QLabel("No se encontraron aplicaciones con ese filtro.")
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
            haystack = f"{app.get('name', '')} {app.get('description', '')} {app.get('id', '')}".lower()
            if q and q not in haystack:
                continue
            card = self._make_card(
                name=str(app.get("name", app.get("id", ""))),
                description=str(app.get("description", "")),
                icon_name=app.get("icon"),
                category=str(app.get("category") or ""),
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
                description="Paquete adicional de Nixpkgs instalado en extraPackages.",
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
            empty = QLabel("No hay aplicaciones adicionales instaladas todavía.")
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

    def _start_nix_search(self) -> None:
        query = self.nix_query_input.text().strip()
        if not query:
            return
        if self.search_thread and self.search_thread.isRunning():
            return
        self.nix_search_btn.setEnabled(False)
        self.nix_status_lbl.setText(f"Buscando «{query}» en Nixpkgs…")
        self.search_thread = NixSearchThread(query)
        self.search_thread.finished_search.connect(self._on_nix_search_done)
        self.search_thread.failed_search.connect(self._on_nix_search_failed)
        self.search_thread.start()

    def _on_nix_search_done(self, results: list[dict[str, str]], query: str) -> None:
        self.nix_search_btn.setEnabled(True)
        self.nixpkgs_results = results
        if results:
            self.nix_status_lbl.setText(f"{len(results)} resultados para «{query}» en Nixpkgs.")
        else:
            self.nix_status_lbl.setText(f"No se encontraron paquetes para «{query}».")
        self._render_nixpkgs_list()

    def _on_nix_search_failed(self, err: str) -> None:
        self.nix_search_btn.setEnabled(True)
        self.nix_status_lbl.setText(f"Error al buscar en Nixpkgs: {err}")

    def _update_batch_bar(self) -> None:
        add_count = len(self.pending_add_modules) + len(self.pending_add_packages)
        rem_count = len(self.pending_remove_modules) + len(self.pending_remove_packages)
        if add_count == 0 and rem_count == 0:
            self.batch_bar.setVisible(False)
            return
        parts: list[str] = []
        if add_count:
            parts.append(f"{add_count} para instalar")
        if rem_count:
            parts.append(f"{rem_count} para quitar")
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
        self.footer_lbl.setText("Sistema actualizado correctamente.")


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("dvilOS Store")
    app.setDesktopFileName("org.dvilos.store")
    win = StoreWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
