{ lib, pkgs, ... }:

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

  # Hide unused launchers from the menu. vim and htop stay installed for the terminal.
  # kwalletmanager, kinfocenter, kmenuedit and drkonqi are required Plasma packages,
  # so only their menu entries are hidden.
  # Plasma looks up data files in ~/.local/share before XDG_DATA_DIRS, and
  # plasmashell puts plasma-workspace and breeze ahead of the system profile.
  # Expose the solid #45596e defaults there so they are the ones actually read.
  xdg.dataFile = (
    let
      solidLayout = pkgs.writeText "dvilos-default-desktop-layout.js" ''
        loadTemplate("org.kde.plasma.desktop.defaultPanel")

        var desktopsArray = desktopsForActivity(currentActivity());
        for (var j = 0; j < desktopsArray.length; j++) {
            desktopsArray[j].wallpaperPlugin = "org.kde.color";
            desktopsArray[j].currentConfigGroup = ["Wallpaper", "org.kde.color", "General"];
            desktopsArray[j].writeConfig("Color", "69,89,110");
        }
      '';
      solidPng = pkgs.runCommand "dvilos-solid-45596e.png" { nativeBuildInputs = [ pkgs.imagemagick ]; } ''
        magick -size 64x64 xc:'#45596e' PNG24:"$out"
      '';
      solidJpg = pkgs.runCommand "dvilos-solid-45596e.jpg" { nativeBuildInputs = [ pkgs.imagemagick ]; } ''
        magick -size 64x64 xc:'#45596e' "$out"
      '';
      layouts = lib.listToAttrs (map (name: {
        name = "plasma/look-and-feel/${name}/contents/layouts/org.kde.plasma.desktop-layout.js";
        value.source = solidLayout;
      }) [
        "org.kde.breeze.desktop"
        "org.kde.breezedark.desktop"
        "org.kde.breezetwilight.desktop"
        "com.github.vinceliuice.WhiteSur"
        "com.github.vinceliuice.WhiteSur-alt"
        "com.github.vinceliuice.WhiteSur-dark"
      ]);
      images = lib.listToAttrs (map (rel: {
        name = "wallpapers/${rel}";
        value.source = if lib.hasSuffix ".png" rel then solidPng else solidJpg;
      }) [
        "Next/contents/images/7680x2160.png"
        "Next/contents/images/1440x2960.png"
        "Next/contents/images/5120x2880.png"
        "Next/contents/images_dark/7680x2160.png"
        "Next/contents/images_dark/1440x2960.png"
        "Next/contents/images_dark/5120x2880.png"
        "WhiteSur/contents/images/3840x2160.jpg"
        "WhiteSur/contents/images_dark/3840x2160.jpg"
        "WhiteSur-dark/contents/images/3840x2160.jpg"
        "WhiteSur-light/contents/images/3840x2160.jpg"
      ]);
    in
    layouts // images
  ) // lib.listToAttrs (map (name: {
    name = "applications/${name}";
    value.text = ''
      [Desktop Entry]
      Type=Application
      Name=Hidden
      Hidden=true
      NoDisplay=true
    '';
  }) [
    "vim.desktop"
    "gvim.desktop"
    "htop.desktop"
    "org.kde.plasma.emojier.desktop"
    "org.kde.kwalletmanager.desktop"
    "org.kde.kinfocenter.desktop"
    "org.kde.kmenuedit.desktop"
    "org.kde.drkonqi.coredump.gui.desktop"
  ]);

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
      # Snappier VM performance
      kdeglobals.KDE.AnimationDurationFactor = 0.25;
      kwinrc.Plugins.blurEnabled = false;
      kcminputrc.Mouse.NaturalScroll = true;
    };
  };
}
