#!/usr/bin/env python3
"""Disable Dolphin folder thumbnails once, preserving other preview choices."""

import fcntl
import os
import shutil
import sys
import tempfile
from pathlib import Path


def dolphin_running():
    uid = os.getuid()
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            if proc.stat().st_uid != uid:
                continue
            comm = (proc / "comm").read_text().strip()
            if comm in ("dolphin", ".dolphin-wrappe", ".dolphin-wrapped"):
                return True
        except OSError:
            continue
    return False


def atomic_write(path, data, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def filter_config(data):
    lines = data.decode("utf-8").splitlines(keepends=True)
    group = ""
    changed = False
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            group = stripped
            continue
        if group != "[PreviewSettings]" or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key.strip().split("[", 1)[0] != "Plugins":
            continue
        ending = "\n" if value.endswith("\n") else ""
        content = value[:-1] if ending else value
        plugins = content.split(",")
        if "directorythumbnail" in plugins:
            plugins = [p for p in plugins if p != "directorythumbnail"]
            lines[i] = key + "=" + ",".join(plugins) + ending
            changed = True
    return ("".join(lines).encode("utf-8"), changed)


def main():
    if os.geteuid() == 0:
        return
    home = Path.home()
    config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    state = Path(os.environ.get("XDG_STATE_HOME") or home / ".local/state")
    directory = state / "dvilos"
    marker = directory / "disabled-folder-previews-v1"
    if marker.exists():
        return
    directory.mkdir(parents=True, exist_ok=True)
    with open(directory / "dolphin-defaults.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if marker.exists() or dolphin_running():
            return
        path = config / "dolphinrc"
        if path.exists():
            target = path.resolve()
            original = target.read_bytes()
            updated, changed = filter_config(original)
            if changed:
                backup = directory / "dolphinrc.before-folder-previews-v1"
                shutil.copy2(target, backup)
                atomic_write(target, updated, target.stat().st_mode & 0o777)
        atomic_write(marker, b"1\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"dvilOS: could not disable folder previews: {error}",
              file=sys.stderr)
