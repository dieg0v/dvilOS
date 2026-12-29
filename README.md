<p align="center">
  <img src="docs/dvilos-logo.png" alt="dvilOS logo" width="112" height="112" />
</p>

<h1 align="center">dvilOS</h1>

A minimal, macOS-inspired NixOS desktop built on KDE Plasma 6.

dvilOS runs on any x86_64 PC or laptop with UEFI, and comes tuned out of the box for Intel MacBooks without a T2 chip (Broadcom Wi-Fi/Bluetooth, trackpad gestures, and macOS-style shortcuts).

![dvilOS 0.2.1 desktop with dvilOS Store](docs/desktop-spotlight.png)

## Design & Highlights

- **Minimal macOS-inspired KDE Plasma 6**: light Finder-style appearance, translucent top menu bar, opaque white popups and menus, left-aligned traffic-light window controls, and an auto-hiding **Crystal Dock** at the bottom of the screen.
- **Spotlight launcher**: [Fuzzel](https://codeberg.org/dnkl/fuzzel) opens with `Cmd+Space` or `Alt+Space`.
- **macOS keyboard shortcuts**: system-wide shortcuts use `Cmd`, including `Cmd+Tab` to switch windows and `Cmd+Q` to close the active window. Ghostty handles its own `Cmd`/`Option` editing shortcuts.
- **Retro cursor**: a pixel-art rotating hourglass appears while the system is busy or an application is starting.
- **Default workspace**: Ghostty as the default terminal, Dolphin with Miller columns and hidden files shown, and a `~/Data` directory with a shortcut on `~/Desktop/Data`.

## Applications

### Included in the base system

Fresh installations include only the minimal dvilOS desktop and core tools: **dvilOS Store**, **Ghostty** (default terminal), **Dolphin**, **Fuzzel**, **Crystal Dock**, System Settings, Wi-Fi and Bluetooth support, the system updater, and basic CLI tools (`git`, `vim`, `curl`, `wget`, `htop`, `tmux`, `tree`). The Live ISO also preinstalls **Firefox** and puts the `Instalar dvilOS` and `dvilOS Store` launchers on the desktop.

### Available in dvilOS Store

All additional applications — including Firefox on fresh installations — are optional and can be installed or removed from **dvilOS Store**, which offers a curated catalog of applications plus the **Nixpkgs (Advanced)** search tab. **Try** runs supported applications without installing them; it is not available for Docker, Virt-Manager, Grok Bot, KDE Utilities, or AutoFirma. In the Live session, you can browse and try applications, but installing and removing them requires an installed system.

- **Browsers**: Firefox, Google Chrome
- **Development**: Visual Studio Code, Cursor, Zed, Docker + Docker Compose, lazydocker, Gitnuro, FileZilla, Beekeeper Studio, Postman, Grok Bot
- **Communication & Calendar**: Thunderbird, Telegram
- **Office & Utilities**: LibreOffice (with Spanish dictionary), Okular, Gwenview, Kate, KCalc, Ark, AutoFirma + Configurador FNMT (integrated with Firefox when both are installed)
- **Downloads**: Motrix
- **Backups**: Vorta (BorgBackup), for encrypted, deduplicated incremental backups
- **Media**: Spotify, VLC
- **Virtualization**: Virt-Manager with libvirt, QEMU/KVM, swtpm, and SPICE USB redirection

dvilOS Store also manages **independent application updates** via its **Updates** tab. Applications you have not updated from the Store are updated together with the system.

- **Update all** updates Store apps to the latest available versions. Afterwards, system updates leave these application versions unchanged. Grok Bot, AutoFirma, Configurador FNMT, and supporting services such as the Docker daemon and QEMU follow the dvilOS release or their own update source.
- **Keep this version** holds an individual app on its current version. If some apps fail to update during **Update all**, the Store automatically keeps them at their previous version and retries the update for the rest. Manual holds remain until you release them; automatically held apps are retried on the next **Update all**.
- **Choose version** lets you switch a held app to another version: the latest available one, a previously recorded one, the current Store version, or the version included with the dvilOS release.
- **Export apps…** saves your installed Store apps, extra packages, and their version settings to a JSON file. **Import apps…**, after confirmation, replaces the current machine's Store apps, extra packages, and their version settings with the contents of that file.

If applying a Store change fails, the Store restores the previous configuration.

## Hardware

- **Broadcom Wi-Fi**: supported on Intel Macs such as the MacBook Pro 2017 (A1708) and MacBook Air 2015 (BCM4360).
- **FaceTime HD webcam**: supported in both the Live ISO and installed systems (e.g. MacBook Air 2015).
- **Bluetooth**: enabled by default and powered on at boot; manage devices from the Bluetooth tray applet.

## Live ISO and Installation

Download the latest available `dvilOS-<version>-x86_64.iso` and its `.sha256` file from [GitHub Releases](https://github.com/dieg0v/dvilOS/releases). If the ISO is published in parts, download every `.part*` file instead and join them as described in [Split ISO downloads](#split-iso-downloads). The Live ISO boots directly into the dvilOS desktop so you can try it without changing your disk.

Optionally verify the download before flashing:

- **macOS**: run `shasum -a 256 dvilOS-<version>-x86_64.iso` and compare the result with the `.sha256` file.
- **Windows (PowerShell)**: run `Get-FileHash .\dvilOS-<version>-x86_64.iso -Algorithm SHA256` and compare the result.
- **Linux**: run `sha256sum -c dvilOS-<version>-x86_64.iso.sha256`.

### Split ISO downloads

Some releases publish the Live ISO in parts (`dvilOS-<version>-x86_64.iso.part00`, `dvilOS-<version>-x86_64.iso.part01`, ...) together with `dvilOS-<version>-x86_64.iso.sha256`. Download every part and the `.sha256` file, join the parts back into the ISO, and verify the checksum before flashing.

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

**Warning:** flashing the ISO erases the USB drive. Double-check which drive you select. The examples below use version 0.2.3; replace the filename with the version you downloaded.

### macOS

- **BalenaEtcher**: open [BalenaEtcher](https://etcher.balena.io/), choose **Flash from file**, select the ISO, choose the USB drive, and click **Flash!**.
- **Terminal**: identify the USB drive, then write the image to the whole disk (replace `diskN` with the actual disk number):

```bash
diskutil list
diskutil unmountDisk /dev/diskN
sudo dd if=dvilOS-0.2.3-x86_64.iso of=/dev/rdiskN bs=4m status=progress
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
sudo dd if=dvilOS-0.2.3-x86_64.iso of=/dev/sdX bs=4M status=progress oflag=sync
```

### Boot and Install

1. Insert the USB drive and boot in UEFI mode. On an **Intel MacBook**, turn on or restart the Mac while holding **Option (⌥)**, then select **EFI Boot**. On other PCs, choose the USB drive from the boot menu. Disable Secure Boot if the firmware prevents the USB from starting.
2. The Live desktop logs in automatically. Try dvilOS and connect to Wi-Fi from the network icon in the top bar.
3. To install, double-click **Instalar dvilOS** on the desktop, or run `sudo dvilos-install` in Ghostty.
4. Follow the wizard to choose a disk (at least 20 GiB; the Live USB is excluded), set the computer name, create your user, and choose the time zone, language and region, and keyboard layout. The installer then offers to encrypt the root partition with **LUKS2**, which is the default if you press Enter. If you enable encryption, its passphrase is required at every boot. The installer always installs **Base + dvilOS Store**; install additional applications afterwards from dvilOS Store. After showing a summary, the installer requires you to type `SI` before **erasing the entire selected disk**. The installer needs an internet connection and downloads the dvilOS release matching the Live ISO version.
5. When installation finishes, remove the USB drive and restart the computer. The installer offers to restart immediately.

### Boot Menu

The boot menu is hidden by default, both on the Live USB and on the installed system, which starts directly.

- **Live USB**: hold **Shift** while powering on. If the menu does not appear, press Esc or F4.
- **Installed system**: press any key while powering on to show the menu.

To choose the startup disk (for example the Live USB), use the firmware's boot picker: on Macs hold **Option (⌥)** while powering on; on PCs it is usually F12, F11 or F9, depending on the manufacturer.

## Desktop Controls

- Inverted (natural) scrolling is disabled by default. The top-bar clock hides the date by default. These defaults are applied once; later changes in System Settings are preserved.
- `Cmd+Space` or `Alt+Space` opens **Fuzzel**.
- `Cmd+D` is available to applications and does not show the desktop.
- On Apple keyboards in media-key mode, **F3** opens **Overview** and **F4** opens **Fuzzel**. Overview also opens with `Ctrl+Up`.
- `Alt+Tab` or `Cmd+Tab` switches between windows from all virtual desktops. There are two virtual desktops; switch between them with `Ctrl+Left` and `Ctrl+Right`.

## Machine-Local Configuration (`/etc/dvilos/local.nix`)

Your computer's name, user, and regional settings are stored in `/etc/dvilos/local.nix`:

```nix
{
  hostname = "dvilOS";
  username = "user";
  fullName = "User";
  authorizedKeys = [ ];
  timezone = "Europe/Madrid";
  locale = "es_ES.UTF-8";
  keymap = "es";
  selectedApps = [ ];
  extraPackages = [ ];
}
```

- `authorizedKeys` is an optional list of public SSH keys. Passwords are never stored in this file.
- `keymap` sets both the console and graphical keyboard layouts.
- `selectedApps` is managed by dvilOS Store.
- `extraPackages` is an optional list of additional Nixpkgs packages, for example `[ "gimp" "kdePackages.kdenlive" ]`. The Store also records some of its installed applications here.

After editing the file, apply your changes:

```bash
sudo nixos-rebuild switch --impure --flake /etc/nixos#dvilOS
```

## Updating dvilOS

dvilOS updates are distributed via GitHub Releases:

- **Top-bar widget**: displays the installed `dvilOS` version, checks for new Releases in the background every 6 hours, highlights available system updates with an orange indicator dot, and asks for confirmation before updating. The confirmation suggests making a backup and offers a shortcut to Vorta, which must be installed from dvilOS Store first. The widget also shows the number of application updates found by the Store's last check, with a shortcut to its **Updates** tab.
- **CLI**:
  - `dvilos-update --check --human` — check GitHub Releases for updates.
  - `dvilos-update` — fetch and install the latest GitHub Release.
  - `dvilos-update --main` — update from the `main` branch instead of the latest Release.
  - `dvilos-update --tag <tag>` — update to a specific tag, for example `v0.2.3`.

The updater stops without changing anything if `/etc/nixos` has uncommitted changes. After updating, it recommends restarting if the kernel or kernel modules changed. The Live session does not run background update checks.

## License

The `dvilOS` configuration, Nix modules, scripts, installer, patches, and original assets in this repository are licensed under the [MIT License](LICENSE).

Third-party packages, themes, drivers, and non-free applications or firmware installed or referenced by `dvilOS` (including the Linux kernel, NixOS/Nixpkgs, KDE Plasma, Crystal Dock, Broadcom firmware, and third-party desktop apps) remain subject to their respective upstream licenses.

This software and its generated ISO images are provided **"as is"**, without warranty of any kind. Always back up your data before installing or updating an operating system.
