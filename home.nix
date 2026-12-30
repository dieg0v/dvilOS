{ config, lib, pkgs, dvilosLocal, ... }:

let
  hiddenLaunchers = {
    "vim.desktop" = pkgs.vim;
    "gvim.desktop" = pkgs.vim;
    "htop.desktop" = pkgs.htop;
    "org.kde.plasma.emojier.desktop" = pkgs.kdePackages.plasma-desktop;
    "org.kde.kwalletmanager.desktop" = pkgs.kdePackages.kwalletmanager;
    "org.kde.kinfocenter.desktop" = pkgs.kdePackages.kinfocenter;
    "org.kde.kmenuedit.desktop" = pkgs.kdePackages.kmenuedit;
    "org.kde.drkonqi.coredump.gui.desktop" = pkgs.kdePackages.drkonqi;
    "kdesystemsettings.desktop" = pkgs.kdePackages.systemsettings;
    "cups.desktop" = pkgs.cups;
  };

  # KService discards Hidden=true entries and then falls back to the system
  # launcher. Preserve the original entry and mark it NoDisplay instead.
  hiddenLauncherFiles = lib.mapAttrs' (name: pkg: {
    name = "applications/${name}";
    value.source = pkgs.runCommand "hidden-${name}" { } ''
      awk '
        /^\[/ { main = ($0 == "[Desktop Entry]") }
        main && /^(Hidden|NoDisplay)=/ { next }
        { print }
        $0 == "[Desktop Entry]" { print "NoDisplay=true" }
      ' ${pkg}/share/applications/${name} > $out
    '';
  }) hiddenLaunchers;

  dvilosCursors = pkgs.callPackage ./pkgs/dvilos-cursors.nix { };

  dvilosColors = pkgs.runCommand "dvilos-light-colors" {
    nativeBuildInputs = [ pkgs.python3 ];
  } ''
    python3 ${./files/make-colors.py} ${pkgs.whitesur-kde}/share/color-schemes/WhiteSur.colors $out
  '';

  dvilosPlasmaTheme = pkgs.runCommand "dvilos-plasma-theme" {
    nativeBuildInputs = [ pkgs.python3 ];
  } ''
    cp -rL ${pkgs.whitesur-kde}/share/plasma/desktoptheme/WhiteSur $out
    chmod -R u+w $out
    python3 ${./files/make-plasma-theme.py} $out ${dvilosColors}
  '';

  # Solid #45596e replacements for Plasma default wallpaper images (Next & WhiteSur)
  solidWallpapers = pkgs.runCommand "dvilos-solid-wallpapers" {
    nativeBuildInputs = [ pkgs.imagemagick ];
  } ''
    mkdir -p $out
    for d in ${pkgs.kdePackages.breeze}/share/wallpapers/*/ ${pkgs.whitesur-kde}/share/wallpapers/*/; do
      name=$(basename "$d")
      cp -rL "$d" "$out/$name"
      chmod -R u+w "$out/$name"
    done
    find "$out" -type f \( -iname "*.png" -o -iname "*.jpg" -o -iname "*.jpeg" \) | while read -r f; do
      case "$f" in
        *.png|*.PNG) magick -size 64x64 xc:"#45596e" PNG24:"$f" ;;
        *) magick -size 64x64 xc:"#45596e" "$f" ;;
      esac
    done
  '';

  # Apply touchpad gesture defaults on any real laptop/Mac trackpad detected by KWin Wayland
  applyTouchpadDefaults = pkgs.writeShellScript "dvilos-touchpad-defaults" ''
    QDBUS="${pkgs.kdePackages.qttools}/bin/qdbus"
    for _ in 1 2 3 4 5; do
      devices=$($QDBUS org.kde.KWin /org/kde/KWin/InputDevice org.kde.KWin.InputDeviceManager.devicesSysNames 2>/dev/null) && break
      sleep 1
    done
    [ -n "$devices" ] || exit 0

    for dev in $devices; do
      path="/org/kde/KWin/InputDevice/$dev"
      is_tp=$($QDBUS org.kde.KWin "$path" org.kde.KWin.InputDevice.touchpad 2>/dev/null || echo false)
      [ "$is_tp" = "true" ] || continue

      $QDBUS org.kde.KWin "$path" org.freedesktop.DBus.Properties.Set \
        org.kde.KWin.InputDevice tapToClick true >/dev/null 2>&1 || true
      $QDBUS org.kde.KWin "$path" org.freedesktop.DBus.Properties.Set \
        org.kde.KWin.InputDevice tapAndDrag true >/dev/null 2>&1 || true

      if [ "$($QDBUS org.kde.KWin "$path" org.kde.KWin.InputDevice.supportsClickMethodAreas 2>/dev/null)" = "true" ]; then
        $QDBUS org.kde.KWin "$path" org.freedesktop.DBus.Properties.Set \
          org.kde.KWin.InputDevice clickMethodAreas true >/dev/null 2>&1 || true
      fi
      if [ "$($QDBUS org.kde.KWin "$path" org.kde.KWin.InputDevice.supportsDisableWhileTyping 2>/dev/null)" = "true" ]; then
        $QDBUS org.kde.KWin "$path" org.freedesktop.DBus.Properties.Set \
          org.kde.KWin.InputDevice disableWhileTyping true >/dev/null 2>&1 || true
      fi
      if [ "$($QDBUS org.kde.KWin "$path" org.kde.KWin.InputDevice.supportsScrollTwoFinger 2>/dev/null)" = "true" ]; then
        $QDBUS org.kde.KWin "$path" org.freedesktop.DBus.Properties.Set \
          org.kde.KWin.InputDevice scrollTwoFinger true >/dev/null 2>&1 || true
      fi
    done
  '';
  # Crystal Dock rewrites its own settings, so install writable copies.
  # Reapply declarative defaults only when those defaults change.
  crystalDockDefaults = ./files/crystal-dock;
  appSelection = import ./modules/apps-selection.nix { inherit lib dvilosLocal; };
  dockLaunchers =
    [ "org.kde.dolphin" "org.dvilos.store" "com.mitchellh.ghostty" ]
    ++ map (app: app.dock) (
      lib.filter (app: app ? dock && appSelection.has app.id) appSelection.all
    )
    ++ [ "systemsettings" ];
  allDockLaunchers =
    [ "org.kde.dolphin" "org.dvilos.store" "com.mitchellh.ghostty" ]
    ++ map (app: app.dock) (lib.filter (app: app ? dock) appSelection.all)
    ++ [ "systemsettings" ];

  seedCrystalDock = pkgs.writeShellScript "dvilos-seed-crystal-dock" ''
    set -eu
    dir="${config.xdg.configHome}/crystal-dock/KDE"
    defaults=${crystalDockDefaults}
    ${pkgs.coreutils}/bin/mkdir -p "$dir"
    if [ "$(${pkgs.coreutils}/bin/readlink "$dir/.dvilos-defaults" || true)" != "$defaults" ]; then
      for name in appearance.conf panel_1.conf; do
        ${pkgs.coreutils}/bin/install -m 0644 "$defaults/$name" "$dir/$name"
      done
      ${lib.optionalString (dockLaunchers != allDockLaunchers) ''
        ${pkgs.gnused}/bin/sed -i 's|^launchers=.*|launchers="${lib.concatStringsSep ";" dockLaunchers}"|' "$dir/panel_1.conf"
      ''}
      ${pkgs.coreutils}/bin/ln -sfn "$defaults" "$dir/.dvilos-defaults"
    fi
  '';

  fuzzelLaunch = pkgs.writeShellScript "dvilos-fuzzel-launch" ''
    ${pkgs.dbus}/bin/dbus-send --session --type=method_call --dest=org.kde.KWin \
      /DvilosLaunchFeedback org.dvilos.LaunchFeedback.start >/dev/null 2>&1 || true
    exec "$@"
  '';

  loadHourglass = pkgs.writeShellScript "dvilos-load-hourglass" ''
    QDBUS=${pkgs.kdePackages.qttools}/bin/qdbus
    for _ in $(seq 1 20); do
      if [ "$($QDBUS org.kde.KWin /Effects org.kde.kwin.Effects.isEffectLoaded dviloshourglass 2>/dev/null)" = true ]; then
        exit 0
      fi
      if [ "$($QDBUS org.kde.KWin /Effects org.kde.kwin.Effects.loadEffect dviloshourglass 2>/dev/null)" = true ]; then
        exit 0
      fi
      sleep 0.5
    done
    echo "dvilOS: could not load the launch hourglass effect" >&2
    exit 1
  '';

  loadOverviewClick = pkgs.writeShellScript "dvilos-load-overview-click" ''
    QDBUS=${pkgs.kdePackages.qttools}/bin/qdbus
    KREAD=${pkgs.kdePackages.kconfig}/bin/kreadconfig6
    if [ "$($KREAD --file "${config.xdg.configHome}/kwinrc" --group Plugins --key dvilosoverviewclickEnabled 2>/dev/null)" = false ]; then
      exit 0
    fi
    for _ in $(seq 1 20); do
      if [ "$($QDBUS org.kde.KWin /Effects org.kde.kwin.Effects.isEffectLoaded dvilosoverviewclick 2>/dev/null)" = true ]; then
        exit 0
      fi
      if [ "$($QDBUS org.kde.KWin /Effects org.kde.kwin.Effects.loadEffect dvilosoverviewclick 2>/dev/null)" = true ]; then
        exit 0
      fi
      sleep 0.5
    done
    echo "dvilOS: could not load the overview single-click effect" >&2
    exit 1
  '';

  migrateInputDesktop = pkgs.writeShellScript "dvilos-migrate-input-desktop" ''
    export DVILOS_BUSCTL="${pkgs.systemd}/bin/busctl"
    export DVILOS_KWRITE="${pkgs.kdePackages.kconfig}/bin/kwriteconfig6"
    export DVILOS_KREAD="${pkgs.kdePackages.kconfig}/bin/kreadconfig6"
    export DVILOS_DBUS_MONITOR="${pkgs.dbus}/bin/dbus-monitor"
    exec ${pkgs.python3}/bin/python3 ${./files/migrate-input-desktop.py} "$@"
  '';

  migratePlasmaDesktop = pkgs.writeShellScript "dvilos-migrate-plasma-desktop" ''
    export DVILOS_QDBUS="${pkgs.kdePackages.qttools}/bin/qdbus"
    exec ${pkgs.python3}/bin/python3 ${./files/migrate-plasma-appletsrc.py}
  '';

  seedPlasmaDesktop = pkgs.writeShellScript "dvilos-seed-plasma-desktop" ''
    set -eu
    state_dir="''${XDG_STATE_HOME:-$HOME/.local/state}/dvilos"
    marker="$state_dir/plasma-seeded-v1"
    appletsrc="''${XDG_CONFIG_HOME:-$HOME/.config}/plasma-org.kde.plasma.desktop-appletsrc"
    ${pkgs.coreutils}/bin/mkdir -p "$state_dir"

    # Never overwrite an already-seeded or existing user Plasma layout
    if [ -f "$marker" ]; then
      exit 0
    fi
    if [ -f "$appletsrc" ] && ${pkgs.gnugrep}/bin/grep -q "plugin=org.dvilos.updater" "$appletsrc"; then
      printf "existing\n" > "$marker"
      exit 0
    fi

    QDBUS="${pkgs.kdePackages.qttools}/bin/qdbus"
    for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
      if $QDBUS org.kde.plasmashell /PlasmaShell >/dev/null 2>&1; then
        break
      fi
      sleep 1
    done

    $QDBUS org.kde.plasmashell /PlasmaShell org.kde.PlasmaShell.evaluateScript '
      desktops().forEach((d) => {
        d.currentConfigGroup = ["General"];
        d.writeConfig("sortMode", -1);
        d.wallpaperPlugin = "org.kde.color";
        d.currentConfigGroup = ["Wallpaper", "org.kde.color", "General"];
        d.writeConfig("Color", "69,89,110");
      });

      panels().forEach((p) => p.remove());
      const panel = new Panel();
      panel.height = 28;
      panel.floating = false;
      panel.alignment = "center";
      panel.location = "top";

      const kickoff = panel.addWidget("org.kde.plasma.kickoff");
      kickoff.currentConfigGroup = ["General"];
      kickoff.writeConfig("icon", "dvilos");

      panel.addWidget("org.kde.plasma.appmenu");
      panel.addWidget("org.kde.plasma.panelspacer");
      panel.addWidget("org.dvilos.updater");
      panel.addWidget("org.kde.plasma.systemtray");
      const clock = panel.addWidget("org.kde.plasma.digitalclock");
      // Date and time on one line, e.g. "mié 30 dic 22:18", in 9 pt Inter.
      clock.currentConfigGroup = ["Appearance"];
      clock.writeConfig("showDate", true);
      clock.writeConfig("dateFormat", "custom");
      clock.writeConfig("customDateFormat", "ddd d MMM");
      clock.writeConfig("dateDisplayFormat", 1);
      clock.writeConfig("autoFontAndSize", false);
      clock.writeConfig("fontFamily", "Inter");
      clock.writeConfig("fontWeight", 400);
      clock.writeConfig("fontSize", 8);
      // Smallest calendar popup the stock clock allows.
      clock.currentConfigGroup = [];
      clock.writeConfig("popupWidth", 396);
      clock.writeConfig("popupHeight", 450);
    ' && printf "seeded\n" > "$marker"
  '';
  # Top bar launcher logo: inverted dvilOS logo when the panel background is dark.
  logoTheme = pkgs.writeShellScript "dvilos-logo-theme" ''
    export DVILOS_QDBUS="${pkgs.kdePackages.qttools}/bin/qdbus"
    exec ${pkgs.python3}/bin/python3 ${./files/dvilos-logo-theme.py} "$@"
  '';

in

{
  home.stateVersion = "26.11";

  xdg.userDirs = {
    enable = true;
    createDirectories = true;
    desktop = "${config.home.homeDirectory}/Desktop";
    documents = "${config.home.homeDirectory}/Documents";
    download = "${config.home.homeDirectory}/Downloads";
    music = "${config.home.homeDirectory}/Music";
    pictures = "${config.home.homeDirectory}/Pictures";
    videos = "${config.home.homeDirectory}/Videos";
  };

  home.sessionVariables = {
    XCURSOR_THEME = "dvilOS-cursors";
    XCURSOR_SIZE = "24";
  };

  home.pointerCursor = {
    enable = true;
    name = "dvilOS-cursors";
    package = dvilosCursors;
    size = 24;
    gtk.enable = true;
    x11.enable = true;
  };

  # Mask KSplash systemd unit and D-Bus activation so no splash screen ever launches
  xdg.configFile."systemd/user/plasma-ksplash.service".text = "";
  # macOS-style shortcuts handled by Ghostty itself (Cmd/Option reach the terminal unchanged)
  xdg.configFile."ghostty/config.ghostty".text = ''
    font-family = JetBrains Mono
    font-size = 12
    keybind = super+c=copy_to_clipboard
    keybind = super+v=paste_from_clipboard
    keybind = super+a=select_all
    keybind = super+d=new_split:right
    keybind = alt+arrow_left=esc:b
    keybind = alt+arrow_right=esc:f
    keybind = super+arrow_left=text:\x01
    keybind = super+arrow_right=text:\x05
    keybind = alt+backspace=text:\x17
    keybind = super+backspace=text:\x15
  '';

  # Iconless macOS Spotlight-style launcher (Fuzzel), replaces KRunner
  xdg.configFile."fuzzel/fuzzel.ini".text = ''
    [main]
    font=Inter:size=13
    icons-enabled=no
    prompt="  "
    placeholder=Buscar...
    width=44
    lines=8
    horizontal-pad=20
    vertical-pad=14
    inner-pad=8
    line-height=26
    layer=overlay
    exit-on-keyboard-focus-loss=yes
    launch-prefix=${fuzzelLaunch}

    [colors]
    background=f5f5f7ee
    text=1d1d1fff
    prompt=6e6e73ff
    placeholder=8e8e93ff
    input=1d1d1fff
    match=007affff
    selection=007affff
    selection-text=ffffffff
    selection-match=ffffffff
    border=d1d1d6ff

    [border]
    width=1
    radius=14
  '';

  # Hide unused launchers from the menu. vim and htop stay installed for the terminal.
  # kwalletmanager, kinfocenter, kmenuedit and drkonqi are required Plasma packages,
  # so only their menu entries are hidden.
  xdg.dataFile = {
    # KRunner is part of plasma-workspace and cannot be uninstalled; block its D-Bus activation
    "dbus-1/services/org.kde.krunner.service".text = ''
      [D-BUS Service]
      Name=org.kde.krunner
      Exec=/run/current-system/sw/bin/true
    '';
    "dbus-1/services/org.kde.KSplash.service".text = ''
      [D-BUS Service]
      Name=org.kde.KSplash
      Exec=/run/current-system/sw/bin/true
    '';
    "wallpapers/Next".source = "${solidWallpapers}/Next";
    "wallpapers/WhiteSur".source = "${solidWallpapers}/WhiteSur";
    "wallpapers/WhiteSur-light".source = "${solidWallpapers}/WhiteSur-light";
    "wallpapers/WhiteSur-dark".source = "${solidWallpapers}/WhiteSur-dark";
    "dolphin/view_properties/global/.directory".text = ''
      [Dolphin]
      Version=4
      ViewMode=3
      ZoomLevel=-1

      [Settings]
      HiddenFilesShown=true
    '';
    "color-schemes/dvilOSLight.colors".source = dvilosColors;
    "plasma/desktoptheme/dvilOS".source = dvilosPlasmaTheme;
    "kxmlgui5/dolphin/dolphinui.rc".source = ./files/dolphinui.rc;
  } // hiddenLauncherFiles;

  home.activation.applyDvilosColors = lib.hm.dag.entryAfter [ "configure-plasma" "linkGeneration" ] ''
    run ${pkgs.python3}/bin/python3 ${./files/apply-colors.py} ${dvilosColors} "${config.xdg.configHome}/kdeglobals"
  '';

  home.activation.applyDvilosPlasmaTheme = lib.hm.dag.entryAfter [ "configure-plasma" "linkGeneration" ] ''
    # Defaults only: keep the theme and decorations the user picked.
    if [ ! -e "${config.xdg.configHome}/kdedefaults/package" ]; then
      if [ -z "$(${pkgs.kdePackages.kconfig}/bin/kreadconfig6 --file "${config.xdg.configHome}/plasmarc" --group Theme --key name)" ]; then
        run ${pkgs.kdePackages.kconfig}/bin/kwriteconfig6 --file "${config.xdg.configHome}/plasmarc" --group Theme --key name dvilOS
      fi
      if [ -z "$(${pkgs.kdePackages.kconfig}/bin/kreadconfig6 --file "${config.xdg.configHome}/kwinrc" --group org.kde.kdecoration2 --key library)" ]; then
        run ${pkgs.kdePackages.kconfig}/bin/kwriteconfig6 --file "${config.xdg.configHome}/kwinrc" --group org.kde.kdecoration2 --key library org.kde.kwin.aurorae
        run ${pkgs.kdePackages.kconfig}/bin/kwriteconfig6 --file "${config.xdg.configHome}/kwinrc" --group org.kde.kdecoration2 --key theme __aurorae__svg__WhiteSur
      fi
    fi
    run ${pkgs.coreutils}/bin/rm -f "${config.xdg.cacheHome}"/plasma_theme_*.kcache
  '';

  # Non-destructive Plasma repair & one-time migrations (never deletes appletsrc
  # or overwrites user clock, wallpaper, or desktop icon positions)
  home.activation.migrateDvilosPlasmaConfig = lib.hm.dag.entryAfter [ "configure-plasma" "linkGeneration" ] ''
    run ${migratePlasmaDesktop}
  '';

  # Migrate before Plasma reads its configuration.
  xdg.configFile."systemd/user/plasma-plasmashell.service.d/dvilos-migrate.conf".text = ''
    [Service]
    ExecStartPre=-${migratePlasmaDesktop}
  '';

  systemd.user.services.dvilos-plasma-migrate = {
    Unit = {
      Description = "Migrate dvilOS Plasma desktop settings";
      PartOf = [ "plasma-workspace.target" ];
      After = [ "plasma-plasmashell.service" "dvilos-plasma-seed.service" ];
      X-Restart-Triggers = [ "${migratePlasmaDesktop}" ];
    };
    Service = {
      Type = "oneshot";
      ExecStart = "${migratePlasmaDesktop}";
    };
    Install = {
      WantedBy = [ "plasma-workspace.target" ];
    };
  };

  # Load the launch feedback effect in the running compositor after an update.
  systemd.user.services.dvilos-hourglass = {
    Unit = {
      Description = "Load dvilOS launch hourglass effect";
      PartOf = [ "plasma-workspace.target" ];
      After = [ "plasma-core.target" "plasma-kwin_wayland.service" ];
      X-Restart-Triggers = [ "${pkgs.callPackage ./pkgs/dvilos-hourglass.nix { }}" ];
    };
    Service = {
      Type = "oneshot";
      ExecStart = "${loadHourglass}";
    };
    Install = {
      WantedBy = [ "plasma-workspace.target" ];
    };
  };

  # Load the Overview single-click effect in the running compositor after an update.
  systemd.user.services.dvilos-overview-click = {
    Unit = {
      Description = "Load dvilOS Overview single-click effect";
      PartOf = [ "plasma-workspace.target" ];
      After = [ "plasma-core.target" "plasma-kwin_wayland.service" ];
      X-Restart-Triggers = [ "${pkgs.callPackage ./pkgs/dvilos-overview-click.nix { }}" ];
    };
    Service = {
      Type = "oneshot";
      ExecStart = "${loadOverviewClick}";
    };
    Install = {
      WantedBy = [ "plasma-workspace.target" ];
    };
  };

  # macOS-style dock: bottom-center, translucent, zooming icons, always auto-hide
  home.activation.seedCrystalDockConfig = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    run ${seedCrystalDock}
  '';

  systemd.user.services.crystal-dock = {
    Unit = {
      Description = "Crystal Dock";
      PartOf = [ "plasma-workspace.target" ];
      After = [ "plasma-workspace.target" "plasma-plasmashell.service" ];
      X-Restart-Triggers = [ "${crystalDockDefaults}" ];
    };
    Service = {
      Type = "simple";
      Environment = [
        "XDG_CURRENT_DESKTOP=KDE"
        "XCURSOR_THEME=dvilOS-cursors"
        "XCURSOR_SIZE=24"
      ];
      ExecStartPre = "${seedCrystalDock}";
      ExecStart = "${pkgs.crystal-dock}/bin/crystal-dock";
      Restart = "on-failure";
      RestartSec = 2;
      # Keep applications launched from the dock running if the dock restarts.
      KillMode = "process";
    };
    Install = {
      WantedBy = [ "plasma-workspace.target" ];
    };
  };

  # One-time pointer, shortcut and screen-edge defaults for new and existing installs.
  home.activation.migrateDvilosInputDesktop = lib.hm.dag.entryAfter [ "configure-plasma" "linkGeneration" ] ''
    run ${migrateInputDesktop}
  '';

  xdg.configFile."systemd/user/plasma-kwin_wayland.service.d/dvilos-input-defaults.conf".text = ''
    [Service]
    ExecStartPre=-${migrateInputDesktop}
  '';

  # KWin has no generic default for pointer speed, so initialize each newly
  # connected mouse or touchpad once and then leave user changes alone.
  systemd.user.services.dvilos-pointer-defaults = {
    Unit = {
      Description = "Apply dvilOS defaults to newly connected mice and touchpads";
      PartOf = [ "plasma-workspace.target" ];
      After = [ "plasma-kwin_wayland.service" ];
      X-Restart-Triggers = [ "${migrateInputDesktop}" ];
    };
    Service = {
      Type = "simple";
      ExecStart = "${migrateInputDesktop} --watch";
      Restart = "on-failure";
      RestartSec = 2;
    };
    Install = {
      WantedBy = [ "plasma-workspace.target" ];
    };
  };

  systemd.user.services.dvilos-logo-theme = {
    Unit = {
      Description = "Match the launcher logo to the panel background";
      PartOf = [ "plasma-workspace.target" ];
      After = [ "plasma-plasmashell.service" "dvilos-plasma-migrate.service" ];
      X-Restart-Triggers = [ "${logoTheme}" ];
    };
    Service = {
      Type = "simple";
      ExecStart = "${logoTheme} --watch";
      Restart = "on-failure";
      RestartSec = 2;
    };
    Install = {
      WantedBy = [ "plasma-workspace.target" ];
    };
  };

  # Seed initial dvilOS Plasma panel & solid #45596e wallpaper once on fresh installs
  systemd.user.services.dvilos-plasma-seed = {
    Unit = {
      Description = "Seed initial dvilOS Plasma top panel and wallpaper once";
      PartOf = [ "plasma-workspace.target" ];
      After = [ "plasma-plasmashell.service" ];
    };
    Service = {
      Type = "oneshot";
      ExecStart = "${seedPlasmaDesktop}";
    };
    Install = {
      WantedBy = [ "plasma-workspace.target" ];
    };
  };

  # Apply macOS-style touchpad defaults on login for any real laptop/Mac trackpad
  systemd.user.services.dvilos-touchpad-defaults = {
    Unit = {
      Description = "Apply dvilOS macOS-style touchpad defaults via KWin D-Bus";
      PartOf = [ "plasma-workspace.target" ];
      After = [ "plasma-kwin_wayland.service" ];
    };
    Service = {
      Type = "oneshot";
      ExecStart = "${applyTouchpadDefaults}";
    };
    Install = {
      WantedBy = [ "plasma-workspace.target" ];
    };
  };

  programs.plasma = {
    enable = true;
    overrideConfig = false;

    workspace = {
      iconTheme = "WhiteSur";
      cursor.theme = "dvilOS-cursors";
      colorScheme = "dvilOSLight";
      theme = "dvilOS";
    };

    fonts = {
      general = { family = "Inter"; pointSize = 10; };
      menu = { family = "Inter"; pointSize = 10; };
      toolbar = { family = "Inter"; pointSize = 10; };
      windowTitle = { family = "Inter"; pointSize = 10; };
      small = { family = "Inter"; pointSize = 8; };
      fixedWidth = { family = "JetBrains Mono"; pointSize = 10; };
    };

    kwin = {
      titlebarButtons = {
        left = [ "close" "minimize" "maximize" ];
        right = [ ];
      };
      # 2 horizontal virtual desktops for trackpad swipes (real hardware) and Ctrl+Left/Right (UTM)
      virtualDesktops = {
        number = 2;
        rows = 1;
      };
    };

    # Alt+Space (Cmd+Space arrives as Alt+Space via xremap) opens Fuzzel
    hotkeys.commands."launch-fuzzel" = {
      name = "Spotlight (Fuzzel)";
      key = "Alt+Space";
      # Apple F4 (Launchpad); xremap also maps it to Alt+Space.
      keys = [ "Launch (B)" "Launch (1)" ];
      command = "fuzzel";
    };

    shortcuts = {
      # Unbind KRunner (defaults: Alt+Space, Alt+F2, Search)
      "services/org.kde.krunner.desktop" = {
        _launch = [ ];
        RunClipboard = [ ];
      };
      # Tapping Meta alone must not open the application launcher; keep Alt+F1
      # macOS Mission Control and virtual desktop switching (works in UTM too)
      kwin = {
        "Show Desktop" = [ ]; # Free Cmd+D for applications.
        # Free Meta+W (Cmd+W) so Ghostty does not open Overview.
        "Overview" = [ "Ctrl+Up" "Launch (A)" "Launch (0)" ];
        "Switch One Desktop to the Left" = [ "Ctrl+Left" "Meta+Ctrl+Left" ];
        "Switch One Desktop to the Right" = [ "Ctrl+Right" "Meta+Ctrl+Right" ];
        # Ctrl+Down: windows of the current application (macOS App Expose).
        "ExposeClass" = [ "Ctrl+F7" "Meta+F7" "Ctrl+Down" ];
        # Free Meta+T (Cmd+T) so Ghostty does not open the tile editor.
        "Edit Tiles" = [ ];
        # Free Meta+Up/Down (Cmd+Up/Down) for document start/end and Dolphin navigation.
        "Window Quick Tile Top" = [ ];
        "Window Quick Tile Bottom" = [ ];
        # Free Meta+Plus/Minus/0 (Cmd+Plus/Minus/0) for application zoom.
        "view_zoom_in" = [ ];
        "view_zoom_out" = [ ];
        "view_actual_size" = [ ];
        # Free Meta+G (Cmd+G) for find next.
        "Grid View" = [ ];
      };
      # Free Meta+1..9 (Cmd+1..9) for Dolphin views and browser tabs.
      plasmashell = {
        "activate application launcher" = "Alt+F1";
      } // builtins.listToAttrs (map (n: {
        name = "activate task manager entry " + toString n;
        value = [ ];
      }) (lib.range 1 9));
      # Free Meta+B (Cmd+B) for bold.
      org_kde_powerdevil."powerProfile" = [ "Battery" ];
      # Free Meta+I (Cmd+I) so Dolphin can open Properties. Keep the Tools key.
      "services/systemsettings.desktop" = {
        _launch = [ "Tools" ];
      };
      # Spectacle defaults that use Meta+R would catch Cmd+R in Ghostty.
      "services/org.kde.spectacle.desktop" = {
        RecordRegion = [ ];
        RecordScreen = [ ];
        RecordWindow = [ ];
      };
    };

    configFile = {
      # Dolphin: Miller columns (ViewMode=3), 16 px icons, hidden files visible
      dolphinrc = {
        General.GlobalViewProps = true;
        ColumnsMode = {
          IconSize = 16;
          PreviewSize = 16;
        };
        CompactMode = {
          IconSize = 16;
          PreviewSize = 16;
        };
      };

      kwinrc."org.kde.kdecoration2" = {
        ButtonsOnLeft = "XIA";
        ButtonsOnRight = "";
        NoPlugin = false;
      };

      # Disable the bouncing app icon; the dvilOS KWin effect shows the animated hourglass.
      klaunchrc = {
        BusyCursorSettings = {
          Bouncing = false;
          Blinking = false;
          Timeout = 5;
        };
        FeedbackStyle = {
          BusyCursor = false;
        };
      };

      # Disable KDE splash loader
      ksplashrc.KSplash = {
        Engine = "none";
        Theme = "None";
      };
      # Ghostty as KDE default terminal (used by Terminal=true apps like htop and Dolphin)
      kdeglobals.General = {
        TerminalApplication = "ghostty";
        TerminalService = "com.mitchellh.ghostty.desktop";
      };
      # Solid #45596e lock screen background (no image)
      kscreenlockerrc = {
        Greeter.WallpaperPlugin = "org.kde.color";
        "Greeter/Wallpaper/org.kde.color/General".Color = "69,89,110";
      };
      # Do not open the top-left menu when tapping Cmd/Meta alone
      kwinrc.ModifierOnlyShortcuts.Meta = "";
      # Smooth desktop animations without feeling sluggish
      kdeglobals.KDE.AnimationDurationFactor = 0.85;
      kwinrc.Plugins = {
        blurEnabled = false;
        dviloshourglassEnabled = true;
        dvilosoverviewclickEnabled = true;
        screenedgeEnabled = false;
        startupfeedbackEnabled = false;
        slidingpopupsEnabled = true;
        overviewEnabled = true;
      };
      # Alt+Tab / Cmd+Tab lists windows from all virtual desktops.
      kwinrc.TabBox.DesktopMode = 0;

      # No screen edge or hot corner actions, in any corner or edge.
      # Plasma defaults the top-left corner to Overview ([Effect-overview]
      # BorderActivate=ElectricTopLeft); F3 and the other Overview shortcuts stay.
      kwinrc.ElectricBorders = {
        TopLeft = "None";
        Top = "None";
        TopRight = "None";
        Right = "None";
        BottomRight = "None";
        Bottom = "None";
        BottomLeft = "None";
        Left = "None";
      };
      kwinrc."Effect-overview" = {
        BorderActivate = "";
        GridBorderActivate = "";
        TouchBorderActivate = "";
        GridTouchBorderActivate = "";
      };
      kwinrc."Effect-windowview" = {
        BorderActivate = "";
        BorderActivateAll = "";
        BorderActivateClass = "";
        BorderActivateClassCurrentDesktop = "";
        TouchBorderActivate = "";
        TouchBorderActivateAll = "";
        TouchBorderActivateClass = "";
        TouchBorderActivateClassCurrentDesktop = "";
      };
      kwinrc."Script-minimizeall".BorderActivate = "";

      # Reveal the auto-hidden dock as soon as the pointer reaches the edge.
      # KWin reads these keys from [Windows] (legacy location).
      kwinrc.Windows = {
        ElectricBorderPushbackPixels = 0;
        ElectricBorderDelay = 0;
        ElectricBorderCooldown = 0;
      };

      # Pointer speed and scrolling are initialized once by migrate-input-desktop.py.
      kcminputrc.Mouse = { cursorTheme = "dvilOS-cursors"; cursorSize = 24; };
    };
  };
}
