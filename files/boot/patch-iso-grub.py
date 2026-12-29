#!/usr/bin/env python3
"""Comment out 'terminal_output console' inside ISO GRUB menu entries, in place.

The replacement keeps the byte length, so the ISO layout and boot records
(El Torito, isohybrid MBR/GPT) are unchanged. Uses mmap so the 3+ GB ISO is
not loaded into memory.
"""
import mmap
import sys

path = sys.argv[1]
marker = b"# Fallback to UEFI console for boot, efifb sometimes has difficulties."
old = b"terminal_output console"
new = b"#terminal_output consol"
assert len(old) == len(new)

with open(path, "r+b") as f:
    data = mmap.mmap(f.fileno(), 0)
    count = 0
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
            count += 1
        pos = j
    data.flush()
    data.close()

# Two copies of grub.cfg live on the ISO: /EFI/BOOT/grub.cfg and the one
# inside /boot/efi.img. Fail if nothing, or an odd number, was patched.
if count == 0 or count % 2 != 0:
    sys.exit(f"unexpected number of patched GRUB entries: {count}")
print(f"patched {count} GRUB menu entries")
