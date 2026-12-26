{ lib, ... }:

{
  home.stateVersion = "26.11";

  # macOS-style shortcuts handled by Ghostty itself (Cmd/Option reach the terminal unchanged)
  xdg.configFile."ghostty/config.ghostty".text = ''
    font-family = JetBrains Mono
    font-size = 12
    keybind = super+c=copy_to_clipboard
    keybind = super+v=paste_from_clipboard
    keybind = super+a=select_all
    keybind = alt+arrow_left=esc:b
    keybind = alt+arrow_right=esc:f
    keybind = super+arrow_left=text:\x01
    keybind = super+arrow_right=text:\x05
    keybind = alt+backspace=text:\x17
    keybind = super+backspace=text:\x15
  '';

  # Animated macOS-style dock (Crystal Dock) replaces the bottom Plasma panel
  xdg.configFile."autostart/crystal-dock.desktop".text = ''
    [Desktop Entry]
    Type=Application
    Name=Crystal Dock
    Exec=crystal-dock
    Icon=crystal-dock
    Terminal=false
    X-KDE-autostart-after=panel
  '';

  # Seed Crystal Dock config on first run (writable copy, so the dock can save changes):
  # floating glass dock at the bottom with Dolphin, Ghostty and System Settings
  home.activation.seedCrystalDockConfig = lib.hm.dag.entryBefore [ "writeBoundary" ] ''
    if [ ! -e "$HOME/.config/crystal-dock" ]; then
      $DRY_RUN_CMD mkdir -p "$HOME/.config/crystal-dock/KDE"
      $DRY_RUN_CMD cp ${./crystal-dock/panel_1.conf} "$HOME/.config/crystal-dock/KDE/panel_1.conf"
      $DRY_RUN_CMD cp ${./crystal-dock/appearance.conf} "$HOME/.config/crystal-dock/KDE/appearance.conf"
      $DRY_RUN_CMD chmod -R u+w "$HOME/.config/crystal-dock"
    fi
  '';

  programs.plasma = {
    enable = true;
    overrideConfig = true;

    workspace = {
      # Exact solid blue from user Mac (#45596e)
      wallpaperPlainColor = "69,89,110";
      iconTheme = "WhiteSur";
      cursor.theme = "WhiteSur-cursors";
      colorScheme = "WhiteSur";
      theme = "WhiteSur";
      windowDecorations = { library = "org.kde.kwin.aurorae"; theme = "__aurorae__svg__WhiteSur"; };    };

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
    };

    # Natural scrolling (macOS direction), including UTM virtual pointer devices
    input.mice = [
      {
        name = "QEMU QEMU USB Tablet";
        vendorId = "0627";
        productId = "0001";
        naturalScroll = true;
      }
      {
        name = "QEMU QEMU USB Mouse";
        vendorId = "0627";
        productId = "0001";
        naturalScroll = true;
      }
    ];

    panels = [
      # macOS-style top menu bar
      {
        location = "top";
        height = 28;
        widgets = [
          {
            kickoff = {
              icon = "view-grid-symbolic";
            };
          }
          "org.kde.plasma.appmenu"
          "org.kde.plasma.panelspacer"
          "org.kde.plasma.systemtray"
          "org.kde.plasma.digitalclock"
        ];
      }
    ];

    configFile = {
      # Disable KDE splash loader
      ksplashrc.KSplash = {
        Engine = "none";
        Theme = "None";
      };
      # Snappier VM performance
      kdeglobals.KDE.AnimationDurationFactor = 0.25;
      kwinrc.Plugins.blurEnabled = false;
      kcminputrc.Mouse.NaturalScroll = true;
    };
  };
}
