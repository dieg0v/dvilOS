{ dvilosLocal, ... }:

{
  # App-aware macOS-style keyboard shortcuts via xremap (KDE Plasma 6 Wayland).
  # Ghostty handles its own Cmd/Option bindings, so leave those keys unchanged there.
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
          };
        }
        {
          name = "GUI apps macOS shortcuts";
          application = {
            not = [ "com.mitchellh.ghostty" "ghostty" "/(?i)ghostty/" ];
          };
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
          application = {
            not = [ "com.mitchellh.ghostty" "ghostty" "/(?i)ghostty/" ];
          };
          remap = {
            "Super-left" = "home";
            "Super-right" = "end";
            "Super-Shift-left" = "Shift-home";
            "Super-Shift-right" = "Shift-end";
          };
        }
      ];
    };
  };
}
