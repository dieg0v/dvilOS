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
      keymap = [
        {
          name = "Global macOS shortcuts";
          remap = {
            "Super-space" = "Alt-space";
            # Apple keyboard F3 (Mission Control) and F4 (Launchpad) in media mode
            "KEY_SCALE" = "C-up";
            "KEY_DASHBOARD" = "Alt-space";
            "Super-tab" = "Alt-tab";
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
            "Super-left" = "home";
            "Super-right" = "end";
            "Super-Shift-left" = "Shift-home";
            "Super-Shift-right" = "Shift-end";
            "Alt-backspace" = "C-backspace";
            "Super-backspace" = [ "Shift-home" "backspace" ];
          };
        }
      ];
    };
  };
}
