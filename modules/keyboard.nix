{ ... }:

{
  # macOS-style shortcuts: Cmd acts like Ctrl for common keys
  services.keyd = {
    enable = true;
    keyboards.default = {
      ids = [ "*" ];
      settings = {
        main = {
          leftmeta = "overload(mac_cmd, leftmeta)";
          rightmeta = "overload(mac_cmd, rightmeta)";
        };
        mac_cmd = {
          space = "A-space";
          tab = "A-tab";
          q = "A-f4";
          c = "C-c";
          v = "C-v";
          x = "C-x";
          a = "C-a";
          z = "C-z";
          s = "C-s";
          f = "C-f";
          w = "C-w";
          t = "C-t";
          n = "C-n";
          r = "C-r";
          l = "C-l";
          left = "home";
          right = "end";
          backspace = "C-backspace";
        };
      };
    };
  };
}
