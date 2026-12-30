{ dvilosLocal, pkgs, ... }:

let
  ghostty = [ "com.mitchellh.ghostty" "ghostty" "/(?i)ghostty/" ];
  dolphin = [ "org.kde.dolphin" ];
  firefox = [ "firefox" "/(?i)firefox/" ];
  chrome = [ "/(?i)chrom/" ];
  # xremap dispatches keymap actions on every auto-repeat. Ignore repeated
  # screenshot shortcuts until one second has passed since the last event.
  screenshot = pkgs.writers.writePython3 "dvilos-screenshot" { } ''
    import fcntl
    import os
    import subprocess
    import sys
    import time

    action = {
        "full": "FullScreenScreenShot",
        "region": "RectangularRegionScreenShot",
        # The same action as Spectacle's Print shortcut.
        "panel": "_launch",
    }[sys.argv[1]]
    state = os.path.join(os.environ["XDG_RUNTIME_DIR"], "dvilos-screenshot.state")
    with open(state, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        text = f.read().strip()
        last = float(text) if text else None
        now = time.monotonic()
        f.seek(0)
        f.truncate()
        f.write(str(now))
        f.flush()
        if last is not None and now - last < 1.0:
            sys.exit(0)

    command = [
        "${pkgs.systemd}/bin/busctl",
        "--user", "call",
        "org.kde.kglobalaccel",
        "/component/org_kde_spectacle_desktop",
        "org.kde.kglobalaccel.Component",
        "invokeShortcut",
        "s",
        action,
    ]
    if sys.argv[1] == "region":
        # Capture and save as soon as the mouse is released, without opening
        # the editor. Keep the normal notification. Run outside xremap's sandbox.
        command = [
            "${pkgs.systemd}"
            "/bin/systemd-run",
            "--user",
            "--collect",
            "--quiet",
            "${pkgs.kdePackages.spectacle}"
            "/bin/spectacle",
            "--region",
            "--background",
            "--release-capture",
        ]

    subprocess.run(command, check=True)
  '';
in
{
  # App-aware macOS-style keyboard shortcuts via xremap (KDE Plasma 6 Wayland).
  # Ghostty handles its own Cmd/Option bindings, so leave those keys unchanged there.
  # xremap uses the first matching definition, so app-specific sections come first.
  services.xremap = {
    enable = true;
    withKDE = true;
    serviceMode = "user";
    userName = dvilosLocal.username;
    watch = true;
    config = {
      modmap = [
        {
          # Leaving the switcher: when Cmd is released KWin closes it, so go back to normal.
          name = "Leave switcher mode when Cmd is released";
          mode = "switcher";
          remap = {
            Super_L.release = { set_mode = "default"; };
            Super_R.release = { set_mode = "default"; };
          };
        }
      ];
      keymap = [
        {
          # System-wide macOS shortcuts, also active in Ghostty.
          name = "Global macOS shortcuts";
          remap = {
            "Super-space" = "Alt-space";
            # Apple keyboard F3 (Mission Control) and F4 (Launchpad) in media mode
            "KEY_SCALE" = "C-up";
            "KEY_DASHBOARD" = "Alt-space";
            # Cmd+Tab opens KWin's switcher, which stays open while Cmd (Meta) is held.
            # Enter "switcher" mode so Cmd+Left/Right reach it as arrow keys.
            "Super-tab" = [
              "Alt-tab"
              { set_mode = "switcher"; }
            ];
            "Super-q" = "Alt-f4";
            # Cmd+M: minimize the active window (KWin: Meta+PgDown).
            "Super-m" = "Super-pagedown";
            # Ctrl+Cmd+Q: lock the session (ksmserver: Meta+L).
            "Super-Ctrl-q" = "Super-l";
            # Opt+Cmd+Esc: force quit (KWin Kill Window: Meta+Ctrl+Esc).
            "Super-Alt-esc" = "Super-C-esc";
            # Cmd+Shift+Q: log out screen with confirmation (Ctrl+Alt+Del).
            "Super-Shift-q" = "C-Alt-delete";
            # Screenshots through Spectacle, matched by key position so the Spanish
            # layout (Shift+3 = middle dot) does not matter.
            # Cmd+Shift+3: full screen.
            "Super-Shift-3" = { launch = [ "${screenshot}" "full" ]; };
            # Cmd+Shift+4: capture and save a rectangular region on mouse release.
            "Super-Shift-4" = { launch = [ "${screenshot}" "region" ]; };
            # Cmd+Shift+5: open Spectacle.
            "Super-Shift-5" = { launch = [ "${screenshot}" "panel" ]; };
          };
        }
        {
          name = "Dolphin macOS shortcuts";
          application = { only = dolphin; };
          remap = {
            # Cmd+I reaches Dolphin unchanged; Properties is bound to Meta+I.
            "Super-i" = "Super-i";
            # Cmd+Shift+G: go to folder (edit location, Ctrl+L).
            "Super-Shift-g" = "C-l";
            # Cmd+1/2/3: icons, list (details, Ctrl+3), columns (Ctrl+4).
            "Super-1" = "C-1";
            "Super-2" = "C-3";
            "Super-3" = "C-4";
            # Cmd+Delete: move to trash (Delete). Elsewhere it deletes to line start.
            "Super-backspace" = "delete";
          };
        }
        {
          name = "Dolphin macOS navigation";
          mode = "default";
          application = { only = dolphin; };
          remap = {
            # Cmd+Up: parent folder (Alt+Up).
            "Super-up" = "Alt-up";
            # Cmd+Down: open the selected item (Return).
            "Super-down" = "enter";
          };
        }
        {
          # Cmd+1..9: Firefox selects tabs with Alt+1..9.
          name = "Firefox macOS tab shortcuts";
          application = { only = firefox; };
          remap = {
            "Super-1" = "Alt-1";
            "Super-2" = "Alt-2";
            "Super-3" = "Alt-3";
            "Super-4" = "Alt-4";
            "Super-5" = "Alt-5";
            "Super-6" = "Alt-6";
            "Super-7" = "Alt-7";
            "Super-8" = "Alt-8";
            "Super-9" = "Alt-9";
          };
        }
        {
          # Cmd+1..9: Chrome selects tabs with Ctrl+1..9.
          name = "Chrome macOS tab shortcuts";
          application = { only = chrome; };
          remap = {
            "Super-1" = "C-1";
            "Super-2" = "C-2";
            "Super-3" = "C-3";
            "Super-4" = "C-4";
            "Super-5" = "C-5";
            "Super-6" = "C-6";
            "Super-7" = "C-7";
            "Super-8" = "C-8";
            "Super-9" = "C-9";
          };
        }
        {
          name = "GUI apps macOS shortcuts";
          application = { not = ghostty; };
          remap = {
            "Super-c" = "C-c";
            "Super-v" = "C-v";
            "Super-x" = "C-x";
            "Super-a" = "C-a";
            "Super-z" = "C-z";
            "Super-Shift-z" = "C-Shift-z";
            "Super-s" = "C-s";
            "Super-d" = "C-d";
            "Super-f" = "C-f";
            "Super-w" = "C-w";
            "Super-t" = "C-t";
            "Super-n" = "C-n";
            "Super-r" = "C-r";
            "Super-l" = "C-l";
            "Super-p" = "C-p";
            "Super-o" = "C-o";
            # Cmd+G: find next (Firefox Ctrl+G).
            "Super-g" = "C-g";
            "Super-b" = "C-b";
            "Super-u" = "C-u";
            # Cmd+I: italic. Dolphin overrides this above with Properties.
            "Super-i" = "C-i";
            "Super-Shift-n" = "C-Shift-n";
            "Super-Shift-t" = "C-Shift-t";
            # Cmd++, Cmd+-, Cmd+0: zoom. On the Spanish layout + is KEY_RIGHTBRACE
            # and - is KEY_SLASH.
            "Super-rightbrace" = "C-rightbrace";
            "Super-slash" = "C-slash";
            "Super-0" = "C-0";
            "Alt-left" = "C-left";
            "Alt-right" = "C-right";
            "Alt-Shift-left" = "C-Shift-left";
            "Alt-Shift-right" = "C-Shift-right";
            "Alt-backspace" = "C-backspace";
            "Super-backspace" = [ "Shift-home" "backspace" ];
          };
        }
        {
          # Cmd+Left/Right = Home/End, except while the Cmd+Tab switcher is open,
          # where the arrows must stay arrows so they move the selection.
          name = "GUI apps Cmd+Left/Right";
          mode = "default";
          application = { not = ghostty; };
          remap = {
            "Super-left" = "home";
            "Super-right" = "end";
            "Super-Shift-left" = "Shift-home";
            "Super-Shift-right" = "Shift-end";
          };
        }
        {
          # Cmd+Up/Down = start/end of document outside Dolphin, and not while
          # the Cmd+Tab switcher is open.
          name = "GUI apps Cmd+Up/Down";
          mode = "default";
          application = { not = ghostty ++ dolphin; };
          remap = {
            "Super-up" = "C-home";
            "Super-down" = "C-end";
          };
        }
      ];
    };
  };

  # Start every region selection empty, as on macOS.
  # User settings still override this system default.
  environment.etc."xdg/spectaclerc".text = ''
    [General]
    rememberSelectionRect=Never
  '';
}
