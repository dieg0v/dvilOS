{ ... }:

{
  home.stateVersion = "26.11";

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

    kwin = {
      titlebarButtons = {
        left = [ "close" "minimize" "maximize" ];
        right = [ ];
      };
    };

    panels = [
      # macOS-style top menu bar
      {
        location = "top";
        height = 28;
        widgets = [
          "org.kde.plasma.kickoff"
          "org.kde.plasma.appmenu"
          "org.kde.plasma.panelspacer"
          "org.kde.plasma.systemtray"
          "org.kde.plasma.digitalclock"
        ];
      }
      # macOS-style floating centered bottom dock
      {
        location = "bottom";
        floating = true;
        lengthMode = "fit";
        alignment = "center";
        height = 48;
        widgets = [
          {
            iconTasks = {
              launchers = [
                "applications:org.kde.dolphin.desktop"
                "applications:com.mitchellh.ghostty.desktop"
                "applications:systemsettings.desktop"
              ];
            };
          }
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
    };
  };
}
