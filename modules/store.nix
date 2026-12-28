{ pkgs, ... }:

let
  dvilosStore = pkgs.callPackage ../pkgs/dvilos-store.nix { };
in
{
  security.polkit.enable = true;
  security.polkit.enablePkexecWrapper = true;
  security.wrappers.pkexec = {
    setuid = true;
    owner = "root";
    group = "root";
    source = "${pkgs.polkit.bin}/bin/pkexec";
  };


  environment.systemPackages = [
    dvilosStore
  ];
}
