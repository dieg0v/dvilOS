{ ... }:

{
  # App-aware macOS-style keyboard shortcuts via xremap (KDE Plasma 6 Wayland)
  services.xremap = {
    enable = true;
    withKDE = true;
    serviceMode = "user";
    userName = "diego";
    watch = true;
    config = {
      keymap = [
        {
          name = "Global macOS shortcuts";
          remap = {
            "Super-space" = "Alt-space";
            "Super-tab" = "Alt-tab";
            "Super-q" = "Alt-f4";
          };
        }
        {
          name = "Ghostty macOS shortcuts";
          application = {
            only = [ "com.mitchellh.ghostty" "ghostty" "/(?i)ghostty/" ];
          };
          remap = {
            "Super-c" = "C-Shift-c";
            "Super-v" = "C-Shift-v";
            "Super-t" = "C-Shift-t";
            "Super-w" = "C-Shift-w";
            "Super-n" = "C-Shift-n";
            "Super-f" = "C-Shift-f";
            "Alt-left" = "Alt-b";
            "Alt-right" = "Alt-f";
            "Super-left" = "C-a";
            "Super-right" = "C-e";
            "Alt-backspace" = "C-w";
            "Super-backspace" = "C-u";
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
