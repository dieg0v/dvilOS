{ pkgs, ... }:

let
  kwiklook = pkgs.callPackage ../pkgs/kwiklook.nix { };
  kwiklookFolderView = pkgs.callPackage ../pkgs/kwiklook-folderview.nix { };
in
{
  # Quick Look in Dolphin (all views including Miller columns) and Plasma Desktop.
  environment.systemPackages = [ kwiklook ];

  home-manager.sharedModules = [
    {
      home.file.".local/share/plasma/plasmoids/org.kde.desktopcontainment".source =
        "${kwiklookFolderView}/share/plasma/plasmoids/org.kde.desktopcontainment";
      home.file.".local/share/plasma/plasmoids/org.kde.plasma.folder".source =
        "${kwiklookFolderView}/share/plasma/plasmoids/org.kde.plasma.folder";
    }
  ];
}
