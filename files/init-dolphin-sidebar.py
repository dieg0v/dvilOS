#!/usr/bin/env python3
"""Set Dolphin's Places sidebar to 200 px once; later resizing is preserved."""

import base64
import fcntl
import os
import shutil
import struct
import sys
import tempfile
from pathlib import Path

WIDTH = 200

# Default Dolphin 26.12 layout, used only when no layout has been saved.
DEFAULT_STATE = (
    "AAAA/wAAAAD9AAAAAwAAAAAAAACWAAABiPwCAAAAAvsAAAAWAGYAbwBsAGQAZQByAHMARABv"
    "AGMAawAAAAAA/////wAAAAAA////+wAAABQAcABsAGEAYwBlAHMARABvAGMAawEAAAAuAAAB"
    "iAAAAFMA////AAAAAQAAAAAAAAAA/AIAAAAB+wAAABAAaQBuAGYAbwBEAG8AYwBrAAAAAAD/"
    "////AAAAAAD///8AAAADAAAAAAAAAAD8AQAAAAH7AAAAGAB0AGUAcgBtAGkAbgBhAGwARABv"
    "AGMAawAAAAAA/////wAAAAAA////AAADQgAAAYgAAAAEAAAABAAAAAgAAAAI/AAAAAEAAAAC"
    "AAAAAQAAABYAbQBhAGkAbgBUAG8AbwBsAEIAYQByAQAAAAD/////AAAAAAAAAAA="
)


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


def resize_state(encoded):
    data = bytearray(base64.b64decode(encoded, validate=True))
    pos = 0

    def take(n):
        nonlocal pos
        if n < 0 or pos + n > len(data):
            raise ValueError("truncated Dolphin window state")
        value = bytes(data[pos:pos + n])
        pos += n
        return value

    def byte():
        return take(1)[0]

    def integer():
        return struct.unpack(">i", take(4))[0]

    def count():
        n = integer()
        if not 0 <= n <= 1000:
            raise ValueError("invalid Dolphin window state")
        return n

    def layout(depth=0):
        if depth > 100:
            raise ValueError("Dolphin window state is too deeply nested")
        marker = byte()
        if marker == 0xFA:
            integer()
        elif marker != 0xFC:
            raise ValueError("unknown Dolphin dock layout")
        orientation = byte()
        places = []
        for _ in range(count()):
            marker = byte()
            if marker == 0xFB:
                n = integer()
                if n == -1:
                    n = 0
                name = take(n).decode("utf-16be")
                byte()  # visibility and floating flags
                offset = pos
                values = [integer() for _ in range(4)]
                if name == "placesDock":
                    places.append((orientation, offset, values))
            elif marker == 0xFC:
                take(16)
                places.extend(layout(depth + 1))
            else:
                raise ValueError("unknown Dolphin dock item")
        return places

    def put(offset, value):
        struct.pack_into(">i", data, offset, value)

    if integer() != 255 or integer() != 0 or byte() != 0xFD:
        raise ValueError("unknown Dolphin window state format")

    changed = False
    for _ in range(count()):
        area = integer()
        offset = pos
        width = integer()
        integer()  # height
        places = layout()
        if area in (0, 1) and places:
            orientation, item_offset, values = places[0]
            # Preserve a floating Places panel.
            put(offset, WIDTH)
            if orientation == 1 and values[1] > 0:
                put(item_offset + 4, WIDTH)
            delta = WIDTH - width if width > 0 else 0
            changed = True

    if changed:
        central_width = struct.unpack(">i", bytes(data[pos:pos + 4]))[0]
        if central_width > delta and central_width > 0:
            put(pos, central_width - delta)

    return base64.b64encode(bytes(data)).decode("ascii"), changed


def update_file(original, legacy=False):
    text = original.decode("utf-8")
    lines = text.splitlines(keepends=True)
    group = ""
    state_header = -1
    found = -1
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            group = stripped
            if group == "[State]":
                state_header = i
            continue
        if group == "[State]" and "=" in line:
            key = line.split("=", 1)[0].strip()
            if key == "State" or key.startswith("State["):
                if found != -1:
                    raise ValueError("multiple saved Dolphin window states")
                found = i

    if found != -1:
        line = lines[found]
        key, value = line.split("=", 1)
        ending = "\n" if value.endswith("\n") else ""
        encoded = value.strip()
        if not encoded:
            raise ValueError("empty Dolphin window state")
        updated, changed = resize_state(encoded)
        if not changed:
            return original
        lines[found] = f"{key}={updated}{ending}"
        return "".join(lines).encode("utf-8")

    if legacy:
        raise ValueError("legacy Dolphin layout found; leaving it unchanged")

    initial, _ = resize_state(DEFAULT_STATE)
    entry = f"State={initial}\n"
    if state_header != -1:
        if not lines[state_header].endswith("\n"):
            lines[state_header] += "\n"
        lines.insert(state_header + 1, entry)
    else:
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        if lines and lines[-1].strip():
            lines.append("\n")
        lines.extend(["[State]\n", entry])
    return "".join(lines).encode("utf-8")


def has_legacy_state(config):
    path = config / "dolphinrc"
    if not path.exists():
        return False
    group = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            group = line
        elif group == "[MainWindow]" and line.startswith("State="):
            return True
    return False


def main():
    if os.geteuid() == 0:
        return
    home = Path.home()
    config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    state = Path(os.environ.get("XDG_STATE_HOME") or home / ".local/state")
    directory = state / "dvilos"
    marker = directory / "dolphin-sidebar-200-v1"
    if marker.exists():
        return
    directory.mkdir(parents=True, exist_ok=True)
    with open(directory / "dolphin-defaults.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if marker.exists() or dolphin_running():
            return
        path = state / "dolphinstaterc"
        target = path.resolve() if path.is_symlink() else path
        exists = target.exists()
        original = target.read_bytes() if exists else b""
        updated = update_file(original, has_legacy_state(config))
        if dolphin_running():
            return
        if exists:
            backup = directory / "dolphinstaterc.before-sidebar-200-v1"
            shutil.copy2(target, backup)
        if updated != original:
            mode = target.stat().st_mode & 0o777 if exists else 0o600
            atomic_write(target, updated, mode)
        atomic_write(marker, b"1\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"dvilOS: could not set Dolphin sidebar width: {error}",
              file=sys.stderr)
