#!/usr/bin/env python3
"""Adjust the boot menu configuration inside a built dvilOS ISO, in place.

Changes, all keeping the byte length, so the ISO layout and boot records
(El Torito, isohybrid MBR/GPT) are unchanged. Uses mmap so the 3+ GB ISO is
not loaded into memory.

1. GRUB menu entries: comment out 'terminal_output console'. nixpkgs writes it
   into every entry and has no option to change it; it switches GRUB away from
   the graphical theme while the kernel loads.
2. GRUB: hide the menu ('set timeout_style=hidden') and boot the default entry
   after 2 seconds. Holding Esc during those 2 seconds shows the menu.
   Also set 'color_normal=white/black' so text printed by gfxterm uses a
   transparent background (black is transparent over the background image).
3. Syslinux (BIOS): hide the menu ('MENU HIDDEN') with a 2 second timeout.
"""
import mmap
import sys

path = sys.argv[1]


def pad(text, length):
    data = text.encode()
    assert len(data) <= length, text
    return data + b" " * (length - len(data))


with open(path, "r+b") as f:
    data = mmap.mmap(f.fileno(), 0)

    # 1. Console mode inside GRUB menu entries.
    marker = b"# Fallback to UEFI console for boot, efifb sometimes has difficulties."
    old = b"terminal_output console"
    new = b"#terminal_output consol"
    entries = 0
    pos = 0
    while True:
        i = data.find(marker, pos)
        if i < 0:
            break
        j = i + len(marker)
        nl = data.find(b"\n", j)
        line_end = data.find(b"\n", nl + 1)
        line = data[nl + 1 : line_end]
        if line.strip() == old:
            start = nl + 1 + (len(line) - len(line.lstrip()))
            data[start : start + len(old)] = new
            entries += 1
        pos = j

    # 2. GRUB: hidden menu, 2 s timeout, transparent gfxterm text background.
    grub_timeouts = 0
    pos = 0
    while True:
        i = data.find(b"\nset timeout=", pos)
        if i < 0:
            break
        end = data.find(b"\n", i + 1)
        value = data[i + len(b"\nset timeout=") : end]
        if value.isdigit():
            data[i + 1 : end] = pad("set timeout=2", end - i - 1)
            grub_timeouts += 1
        pos = end

    grub_hidden = 0
    comment = b"# This message will only be viewable on the default (UEFI) console."
    pos = 0
    while True:
        i = data.find(comment, pos)
        if i < 0:
            break
        data[i : i + len(comment)] = pad("set timeout_style=hidden", len(comment))
        grub_hidden += 1
        pos = i + len(comment)

    echo_block = b'''echo ""
echo "Loading graphical boot menu..."
echo ""
echo "Press 't' to use the text boot menu on this console..."
echo ""'''
    grub_colors = 0
    pos = 0
    while True:
        i = data.find(echo_block, pos)
        if i < 0:
            break
        data[i : i + len(echo_block)] = pad("set color_normal=white/black", len(echo_block))
        grub_colors += 1
        pos = i + len(echo_block)

    # 3. Syslinux (BIOS).
    syslinux = 0
    pos = 0
    while True:
        i = data.find(b"\nTIMEOUT ", pos)
        if i < 0:
            break
        end = data.find(b"\n", i + 1)
        if data[i + len(b"\nTIMEOUT ") : end].strip().isdigit() and b"UI vesamenu" in data[end : end + 40]:
            data[i + 1 : end] = pad("TIMEOUT 20", end - i - 1)
            syslinux += 1
        pos = end

    syslinux_hidden = 0
    syslinux_comment = b"#                                FG:AARRGGBB  BG:AARRGGBB   shadow"
    pos = 0
    while True:
        i = data.find(syslinux_comment, pos)
        if i < 0:
            break
        data[i : i + len(syslinux_comment)] = pad("MENU HIDDEN", len(syslinux_comment))
        syslinux_hidden += 1
        pos = i + len(syslinux_comment)

    data.flush()
    data.close()

# Two copies of grub.cfg live on the ISO: /EFI/BOOT/grub.cfg and the one
# inside /boot/efi.img. Fail if nothing, or an odd number, was patched.
if entries == 0 or entries % 2 != 0:
    sys.exit(f"unexpected number of patched GRUB entries: {entries}")
if (grub_timeouts, grub_hidden, grub_colors) != (2, 2, 2):
    sys.exit(f"unexpected GRUB menu patches: {grub_timeouts}, {grub_hidden}, {grub_colors}")
if (syslinux, syslinux_hidden) != (1, 1):
    sys.exit(f"unexpected syslinux patches: {syslinux}, {syslinux_hidden}")
print(f"patched {entries} GRUB menu entries, hid the GRUB and syslinux menus")
