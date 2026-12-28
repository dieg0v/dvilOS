{ lib, dvilosLocal }:

let
  catalog = import ./apps-catalog.nix;
  all = lib.concatMap (category: category.apps) catalog;
  allIds = map (app: app.id) all;
  includeApps = dvilosLocal.includeApps or true;

  # An explicit selection takes precedence over the legacy includeApps flag.
  requested =
    if dvilosLocal ? selectedApps then dvilosLocal.selectedApps
    else if includeApps == true then allIds
    else [ ];

  validList = builtins.isList requested && builtins.all builtins.isString requested;
  unknown = if validList then lib.subtractLists allIds requested else [ ];

  selected =
    if !(builtins.isBool includeApps) then
      throw "includeApps in /etc/dvilos/local.nix must be true or false."
    else if !validList then
      throw "selectedApps in /etc/dvilos/local.nix must be a list of application ID strings."
    else if unknown != [ ] then
      throw (
        "Unknown application IDs in selectedApps (/etc/dvilos/local.nix): "
        + builtins.concatStringsSep ", " unknown
        + ". Available IDs: "
        + builtins.concatStringsSep ", " allIds
      )
    else requested;

  has = id: builtins.elem id selected;
in
{
  inherit catalog all selected has;
}
