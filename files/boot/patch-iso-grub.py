#!/usr/bin/env python3
"""Hide the boot menus inside a built dvilOS ISO, in place.

Changes keep the byte length, so the ISO layout and boot records
(El Torito, isohybrid MBR/GPT) are unchanged. Uses mmap so the 3+ GB ISO is
not loaded into memory.

1. GRUB: hide the menu ('set timeout_style=hidden') and boot the default entry
   after 2 seconds. Holding Shift during those 2 seconds shows the menu.
2. Syslinux (BIOS): hide the menu ('MENU HIDDEN') with a 2 second timeout.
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

    # 1. GRUB: hidden menu, 2 s timeout.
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

    # 2. Syslinux (BIOS).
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
# inside /boot/efi.img.
if (grub_timeouts, grub_hidden) != (2, 2):
    sys.exit(f"unexpected GRUB menu patches: {grub_timeouts}, {grub_hidden}")
if (syslinux, syslinux_hidden) != (1, 1):
    sys.exit(f"unexpected syslinux patches: {syslinux}, {syslinux_hidden}")
print("hid the GRUB and syslinux menus")
