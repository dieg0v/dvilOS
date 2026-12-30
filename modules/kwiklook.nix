{ pkgs, ... }:

let
  kwiklook = pkgs.callPackage ../pkgs/kwiklook.nix { };
in
{
  # Quick Look in Dolphin: Space previews the selected file.
  environment.systemPackages = [ kwiklook ];
}
