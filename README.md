<p align="center">
  <img src="docs/dvilos-logo.png" alt="dvilOS logo" width="112" height="112" />
</p>

<h1 align="center">dvilOS</h1>

A minimal, macOS-inspired NixOS desktop flake built on KDE Plasma 6.

dvilOS runs on any x86_64 PC or laptop with UEFI, and comes tuned out of the box for Intel MacBooks without a T2 chip (Broadcom Wi-Fi/Bluetooth, trackpad gestures, and macOS-style shortcuts).

![dvilOS desktop with Fuzzel launcher](docs/desktop-spotlight.png)

## Design & Highlights

- **Minimal macOS-inspired KDE Plasma 6**: light Finder-style color scheme (`dvilOSLight`, `#007aff` accent), solid `#45596e` desktop/lock/SDDM background, translucent top menu bar, opaque light popups and menus (`#f5f5f7`), left-aligned traffic-light window controls, and no dock.
- **Iconless Spotlight launcher**: [Fuzzel](https://codeberg.org/dnkl/fuzzel) bound to `Cmd+Space` (via `xremap` -> `Alt+Space`), with KRunner disabled and Meta-tap menu trigger turned off.
- **macOS keyboard shortcuts**: system-wide `xremap` keymap translating `Cmd` shortcuts to Linux equivalents while keeping `Cmd`/`Option` native in Ghostty.
- **Custom retro cursor**: `dvilOS-cursors` inherits WhiteSur cursors and replaces busy/loading cursors (`wait`, `progress`, `left_ptr_watch`, etc.) with a pixel-art rotating hourglass; Plasma's bouncing launch icon is disabled.
- **Default workspace**: Ghostty as the default terminal, Dolphin configured for Miller columns with hidden files shown, and a declarative `~/Data` directory with a shortcut on `~/Desktop/Data`.

## Installed Applications

- **Browsers**: Firefox (with AutoFirma & FNMT policies), Google Chrome
- **Development**: Cursor, Zed, Ghostty, Docker + Docker Compose, lazydocker, Gitnuro, FileZilla, Beekeeper Studio, Postman, Grok Bot (`pkgs/grok-bot.nix`)
- **Communication & Calendar**: Thunderbird, Telegram
- **Office & Utilities**: LibreOffice (Qt6 + `es_ES` dictionary), Okular, Gwenview, Kate, KCalc, Ark, AutoFirma, Configurador FNMT
- **Downloads**: Motrix
- **Backups**: Vorta (BorgBackup), for Time Machine-style incremental backups
- **Media**: Spotify, VLC
- **Virtualization**: Virt-Manager with libvirt, QEMU/KVM, swtpm, and SPICE USB redirection

## Hardware

- **Broadcom Wi-Fi**: redistributable firmware for `brcmfmac` (e.g. MacBook Pro 2017 A1708) and the `broadcom-sta` (`wl`) driver for BCM4360 Macs (e.g. MacBook Air 2015).
- **Bluetooth**: enabled by default and powered on at boot; Plasma 6 includes BlueDevil for the tray applet and device management.

## Repository Layout

```text
.
├── flake.nix                  # Flake inputs (nixpkgs, home-manager, plasma-manager, xremap, autofirma-nix)
├── configuration.nix          # Base system, dvilOS branding, locale, user, and ~/Data tmpfiles
├── hardware-configuration.nix # Hardware and filesystem mounts
├── home.nix                   # Home Manager + Plasma 6, Fuzzel, Ghostty, cursor, and theme setup
├── modules/
│   ├── desktop.nix            # Plasma 6, SDDM theme, PipeWire, fonts, Ghostty software-GL wrapper
│   ├── keyboard.nix           # macOS-style xremap keybindings
│   ├── hardware-mac.nix       # Broadcom Wi-Fi drivers, redistributable firmware, and Bluetooth
│   └── apps.nix               # Desktop, dev, office, Docker, and Spanish e-signature tools
├── pkgs/
│   ├── dvilos-cursors.nix     # Custom cursor theme with retro rotating hourglass busy cursor
│   └── grok-bot.nix           # Official Linux .deb package for Grok Bot
└── files/                     # Color scheme, Plasma SVG theme patcher, hourglass generator, Dolphin UI
```

## Usage

Rebuild and activate the configuration:

```bash
sudo nixos-rebuild switch --impure --flake /etc/nixos#dvilOS
```

## Machine-Local Configuration (`/etc/dvilos/`)

Machine-specific identity and regional settings live outside this repository so the public flake stays free of usernames, passwords, and SSH keys:

- `/etc/dvilos/local.nix`: sets `hostname`, `username`, `fullName`, optional public `authorizedKeys`, `timezone`, `locale`, and `keymap` (passwords are never stored in Nix files; they live only as hashes in `/etc/shadow`).
- `/etc/dvilos/hardware-configuration.nix`: machine-specific disk and hardware configuration.

Example `/etc/dvilos/local.nix`:

```nix
{
  hostname = "dvilOS";
  username = "user";
  fullName = "User";
  authorizedKeys = [ ];
  timezone = "Europe/Madrid";
  locale = "es_ES.UTF-8";
  keymap = "es";
}
```

If omitted, `timezone`, `locale`, and `keymap` default to the values shown above. `keymap` sets both the console and graphical keyboard layouts.

## Updating dvilOS

System versions are tracked in the single `VERSION` file at the repository root and distributed via GitHub Releases:

- **Top-bar widget**: displays the installed `dvilOS` version, checks for new Releases in the background every 6 hours, highlights available updates with an orange indicator dot, and asks for confirmation (with a Vorta backup shortcut) before updating.
- **CLI**:
  - `dvilos-update --check --human` — check GitHub Releases and update the local status cache.
  - `dvilos-update` — fetch the latest GitHub Release over HTTPS and run `sudo nixos-rebuild switch --impure --flake /etc/nixos#dvilOS`.
  - `dvilos-update --main` — update from the `main` branch instead of the latest Release.
