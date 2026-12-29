<p align="center">
  <img src="docs/dvilos-logo.png" alt="dvilOS logo" width="112" height="112" />
</p>

<h1 align="center">dvilOS</h1>

A minimal, macOS-inspired NixOS desktop flake built on KDE Plasma 6.

dvilOS runs on any x86_64 PC or laptop with UEFI, and comes tuned out of the box for Intel MacBooks without a T2 chip (Broadcom Wi-Fi/Bluetooth, trackpad gestures, and macOS-style shortcuts).

![dvilOS 0.2.1 desktop with dvilOS Store](docs/desktop-spotlight.png)

## Design & Highlights

- **Minimal macOS-inspired KDE Plasma 6**: light Finder-style color scheme (`dvilOSLight`, `#007aff` accent), solid `#45596e` desktop/lock/SDDM background, translucent top menu bar, opaque light popups and menus (`#f5f5f7`), left-aligned traffic-light window controls, and no dock.
- **Iconless Spotlight launcher**: [Fuzzel](https://codeberg.org/dnkl/fuzzel) bound to `Cmd+Space` (via `xremap` -> `Alt+Space`), with KRunner disabled and Meta-tap menu trigger turned off.
- **macOS keyboard shortcuts**: system-wide `xremap` keymap translating `Cmd` shortcuts to Linux equivalents while keeping `Cmd`/`Option` native in Ghostty.
- **Custom retro cursor**: `dvilOS-cursors` inherits WhiteSur cursors and replaces busy/loading cursors (`wait`, `progress`, `left_ptr_watch`, etc.) with a pixel-art rotating hourglass; Plasma's bouncing launch icon is disabled.
- **Default workspace**: Ghostty as the default terminal, Dolphin configured for Miller columns with hidden files shown, and a declarative `~/Data` directory with a shortcut on `~/Desktop/Data`.

## Applications

### Included in the base system

Fresh installations include only the minimal dvilOS desktop and core tools: **dvilOS Store**, **Ghostty** (default terminal), **Dolphin**, **Fuzzel**, **Crystal Dock**, Wi-Fi and Bluetooth support, the system updater, and basic CLI tools (`git`, `vim`, `curl`, `wget`, `htop`, `tmux`, `tree`). The Live ISO also preinstalls **Firefox** and the `Instalar dvilOS` launcher.

### Available in dvilOS Store

All additional applications — including Firefox on fresh installations — are optional and can be installed, removed, or tried on the fly (`nix run`) from **dvilOS Store**, backed by the curated catalog in [`dieg0v/dvilOS-store`](https://github.com/dieg0v/dvilOS-store) plus advanced Nixpkgs search:

- **Browsers**: Firefox (with AutoFirma & FNMT policies), Google Chrome
- **Development**: Visual Studio Code, Cursor, Zed, Docker + Docker Compose, lazydocker, Gitnuro, FileZilla, Beekeeper Studio, Postman, Grok Bot (`pkgs/grok-bot.nix`)
- **Communication & Calendar**: Thunderbird, Telegram
- **Office & Utilities**: LibreOffice (Qt6 + `es_ES` dictionary), Okular, Gwenview, Kate, KCalc, Ark, AutoFirma, Configurador FNMT
- **Downloads**: Motrix
- **Backups**: Vorta (BorgBackup), for Time Machine-style incremental backups
- **Media**: Spotify, VLC
- **Virtualization**: Virt-Manager with libvirt, QEMU/KVM, swtpm, and SPICE USB redirection

dvilOS Store also manages **independent application updates** via its **Updates** tab: Store apps use a machine-local Nixpkgs pin in `/etc/dvilos/apps-pins.json` instead of the base OS release pin, so OS upgrades never force app version changes. You can update all apps at once, manually hold individual apps on their current version (apps that fail to build are held automatically so the rest still update), pick a previously used Nixpkgs commit for any held app, and export/import your app set and pins between machines.

## Hardware

- **Broadcom Wi-Fi**: redistributable firmware for `brcmfmac` (e.g. MacBook Pro 2017 A1708) and the `broadcom-sta` (`wl`) driver for BCM4360 Macs (e.g. MacBook Air 2015).
- **FaceTime HD webcam**: the `facetimehd` driver and its firmware are enabled in both the Live ISO and installed systems (e.g. MacBook Air 2015).
- **Bluetooth**: enabled by default and powered on at boot; Plasma 6 includes BlueDevil for the tray applet and device management.

## Live ISO and Installation

Download the latest available `dvilOS-<version>-x86_64.iso` and its `.sha256` file from [GitHub Releases](https://github.com/dieg0v/dvilOS/releases). If the ISO is published in parts, download every `.part*` file instead and join them as described in [Split ISO downloads](#split-iso-downloads). The Live ISO boots directly into the dvilOS desktop so you can try it without changing your disk.

Optionally verify the download before flashing:

- **macOS**: run `shasum -a 256 dvilOS-<version>-x86_64.iso` and compare the result with the `.sha256` file.
- **Windows (PowerShell)**: run `Get-FileHash .\dvilOS-<version>-x86_64.iso -Algorithm SHA256` and compare the result.
- **Linux**: run `sha256sum -c dvilOS-<version>-x86_64.iso.sha256`.

### Split ISO downloads

GitHub Releases limits individual files to 2 GiB. When the Live ISO is larger, it is published in parts (`dvilOS-<version>-x86_64.iso.part00`, `dvilOS-<version>-x86_64.iso.part01`, ...) together with `dvilOS-<version>-x86_64.iso.sha256`. Download every part and the `.sha256` file, join the parts back into the ISO, and verify the checksum before flashing.

**macOS / Linux**

```bash
cat dvilOS-<version>-x86_64.iso.part* > dvilOS-<version>-x86_64.iso
```

Then check the checksum with `shasum -a 256 -c dvilOS-<version>-x86_64.iso.sha256` on macOS, or `sha256sum -c dvilOS-<version>-x86_64.iso.sha256` on Linux.

**Windows (CMD)**

```cmd
copy /b dvilOS-<version>-x86_64.iso.part00 + dvilOS-<version>-x86_64.iso.part01 dvilOS-<version>-x86_64.iso
```

If there are more parts, list them all in order before the output file name. Then run `certutil -hashfile dvilOS-<version>-x86_64.iso SHA256` and compare the result with the contents of the `.sha256` file.

**Warning:** flashing the ISO erases the USB drive. Double-check which drive you select. The examples below use version 0.2.0; replace the filename with the version you downloaded.

### macOS

- **BalenaEtcher**: open [BalenaEtcher](https://etcher.balena.io/), choose **Flash from file**, select the ISO, choose the USB drive, and click **Flash!**.
- **Terminal**: identify the USB drive, then write the image to the whole disk (replace `diskN` with the actual disk number):

```bash
diskutil list
diskutil unmountDisk /dev/diskN
sudo dd if=dvilOS-0.2.0-x86_64.iso of=/dev/rdiskN bs=4m status=progress
diskutil eject /dev/diskN
```

### Windows

- **BalenaEtcher**: select the ISO and the USB drive, then click **Flash!**.
- **Rufus**: select the USB drive and the ISO, click **Start**, and choose **Write in DD Image mode** when prompted.
- **Ventoy**: install [Ventoy](https://www.ventoy.net/) on the USB drive, then copy the ISO file onto the Ventoy data partition.

### Linux

- **BalenaEtcher**: select the ISO and the USB drive, then click **Flash!**.
- **GNOME Disks**: select the USB drive, open the drive menu (⋮), choose **Restore Disk Image…**, and select the ISO.
- **Terminal**: find the USB drive with `lsblk`, unmount any mounted partitions on it, and write to the whole disk (replace `sdX`; do not add a partition number):

```bash
lsblk
sudo dd if=dvilOS-0.2.0-x86_64.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

### Boot and Install

1. Insert the USB drive and boot in UEFI mode. On an **Intel MacBook**, turn on or restart the Mac while holding **Option (⌥)**, then select **EFI Boot**. On other PCs, choose the USB drive from the boot menu. Disable Secure Boot if the firmware prevents the USB from starting.
2. The Live desktop logs in automatically. Try dvilOS and connect to Wi-Fi from the network icon in the top bar.
3. To install, double-click **Instalar dvilOS** on the desktop, or run `sudo dvilos-install` in Ghostty.
4. Follow the wizard to choose a disk and create your user. The installer requires you to type `SI` before **erasing the entire selected disk**. Choose the **base** installation (the same lightweight desktop as the Live ISO) or the **customizable** installation with applications. The latter opens an interactive checklist with all applications selected: use the arrow keys to move, **Space** to select or deselect an application, **A** to select or deselect all, **Enter** to confirm, and **Q** or **Esc** to go back. A summary of the selected applications is shown before continuing. You can also encrypt the root partition with **LUKS2**; its passphrase is then required at every boot. The installer needs an internet connection.
5. When installation finishes, restart the computer and remove the USB drive.

### Boot Menu

The boot menu is hidden by default, both on the Live USB and on the installed system, which starts directly.

To show it, **hold F4 while powering on** (or keep tapping it) until the menu appears. F4 is used instead of Esc because Esc opens the firmware setup on many PCs, and unlike Shift or Ctrl it is a normal key that all three boot loaders detect the same way:

- **Live USB (UEFI, GRUB)**: the menu stays hidden for about 2 seconds before starting dvilOS Live, so there is a short window to press F4. The menu offers safe options such as *No modesetting*. Esc, and usually a held Shift, also show this menu.
- **Live USB (BIOS, syslinux)**: the menu is hidden too, and pressing F4 (or almost any other key) during the timeout shows it.
- **Installed system (systemd-boot)**: hold or tap F4 from the moment the computer turns on. Space and most other normal keys also work; a held Shift or Ctrl alone is usually not detected. The menu lists the previous dvilOS generations, which is useful if an update causes problems.

On Apple keyboards whose top row sends media keys, hold **Fn** together with F4.

To choose the startup disk (for example the Live USB), use the firmware's boot picker: on Macs hold **Option (⌥)** while powering on; on PCs it is usually F12, F11 or F9, depending on the manufacturer.

### Build the ISO

GitHub Actions builds and attaches the Live ISO to the corresponding GitHub Release whenever a `v*` tag is pushed. It can also be started manually from the **Release Live ISO** workflow. If the ISO exceeds 1900 MiB, the workflow splits it into parts (see [Split ISO downloads](#split-iso-downloads)). ISO files are retained for the three newest releases that contain them; older releases and their tags remain available.

To build it locally:

```bash
nix build .#nixosConfigurations.dvilOS-iso.config.system.build.isoImage
```

## Desktop Controls

- Mouse and touchpad pointer speed defaults to `0.6`, with inverted (natural) scrolling disabled. The top-bar clock hides the date by default. These defaults are applied once; later changes in System Settings are preserved.
- `Cmd+D` is available to applications and no longer shows the desktop.
- On Apple keyboards, **F3** opens Overview and **F4** opens Fuzzel.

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
│   ├── hardware-mac.nix       # Broadcom Wi-Fi, FaceTime HD webcam, firmware, and Bluetooth
│   ├── iso.nix              # Live desktop ISO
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

- `/etc/dvilos/local.nix`: sets `hostname`, `username`, `fullName`, optional public `authorizedKeys`, `timezone`, `locale`, `keymap`, `includeApps`, `selectedApps`, and `extraPackages` (passwords are never stored in Nix files; they live only as hashes in `/etc/shadow`).
- `/etc/dvilos/hardware-configuration.nix`: machine-specific disk and hardware configuration.
- `/etc/dvilos/apps-pins.json`: machine-local Nixpkgs pin, per-app holds, and commit history managed by dvilOS Store (absent on fresh installs, which default to the release's own Nixpkgs).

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
  includeApps = true;
  selectedApps = [ "chrome" "docker" ];
  extraPackages = [ ];
}
```

If omitted, `timezone`, `locale`, and `keymap` default to the values shown above. `includeApps` defaults to `true`, so existing installations keep all applications. Set it to `false` for the base profile, or back to `true` for the full profile, then rebuild the system. `keymap` sets both the console and graphical keyboard layouts.

`selectedApps` takes precedence over `includeApps` and installs only the listed catalog applications (including `firefox`) on top of the base system and `dvilOS Store`. The available IDs are defined in `modules/apps-catalog.nix`; an empty list installs no additional catalog applications. If `selectedApps` is omitted, `includeApps` controls the installation as before (defaulting to `true` for existing installs).

`extraPackages` is an optional list of additional Nixpkgs attribute names, for example `[ "gimp" "kdePackages.kdenlive" ]`. It defaults to `[ ]` and is installed with either profile. These packages follow the Store Nixpkgs pin in `/etc/dvilos/apps-pins.json` (or the base release Nixpkgs if no pin is set).

## Updating dvilOS

System versions are tracked in the single `VERSION` file at the repository root and distributed via GitHub Releases:

- **Top-bar widget**: displays the installed `dvilOS` version, checks for new Releases in the background every 6 hours, highlights available updates with an orange indicator dot, and asks for confirmation (with a Vorta backup shortcut) before updating.
- **CLI**:
  - `dvilos-update --check --human` — check GitHub Releases and update the local status cache.
  - `dvilos-update` — fetch the latest GitHub Release over HTTPS and run `sudo nixos-rebuild switch --impure --flake /etc/nixos#dvilOS`.
  - `dvilos-update --main` — update from the `main` branch instead of the latest Release.

## License

The `dvilOS` configuration, Nix modules, scripts, installer, patches, and original assets in this repository are licensed under the [MIT License](LICENSE).

Third-party packages, themes, drivers, and non-free applications or firmware installed or referenced by `dvilOS` (including the Linux kernel, NixOS/Nixpkgs, KDE Plasma, Crystal Dock, Broadcom firmware, and third-party desktop apps) remain subject to their respective upstream licenses.

This software and its generated ISO images are provided **"as is"**, without warranty of any kind. Always back up your data before installing or updating an operating system.
