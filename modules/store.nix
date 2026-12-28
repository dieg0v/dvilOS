{ pkgs, ... }:

let
  dvilosStore = pkgs.callPackage ../pkgs/dvilos-store.nix { };
in
{
  security.polkit.enable = true;

  environment.systemPackages = [
    dvilosStore
  ];
}
