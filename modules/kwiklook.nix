{ pkgs, ... }:

let
  kwiklook = pkgs.callPackage ../pkgs/kwiklook.nix { };
  kwiklookFolderView = pkgs.callPackage ../pkgs/kwiklook-folderview.nix { };
  kwiklookFocus = pkgs.runCommand "dvilos-kwiklook-focus" { } ''
    dir="$out/share/kwin/scripts/dviloskwiklookfocus"
    mkdir -p "$dir/contents/code"
    cp ${../files/kwin-kwiklook-focus/main.js} "$dir/contents/code/main.js"
    cp ${../files/kwin-kwiklook-focus/metadata.json} "$dir/metadata.json"
  '';
in
{
  # Quick Look in Dolphin (all views including Miller columns) and Plasma Desktop.
  environment.systemPackages = [ kwiklook kwiklookFocus ];

  home-manager.sharedModules = [
    {
      home.file.".local/share/plasma/plasmoids/org.kde.desktopcontainment".source =
        "${kwiklookFolderView}/share/plasma/plasmoids/org.kde.desktopcontainment";
      home.file.".local/share/plasma/plasmoids/org.kde.plasma.folder".source =
        "${kwiklookFolderView}/share/plasma/plasmoids/org.kde.plasma.folder";
    }
  ];
}
