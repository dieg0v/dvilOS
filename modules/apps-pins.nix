# Machine-local nixpkgs pinning for dvilOS Store applications.
# Reads /etc/dvilos/apps-pins.json (passed via specialArgs.dvilosAppsPins)
# so Store app versions stay independent of the base dvilOS release.
{ lib, pkgs, dvilosAppsPins ? { }, baseNixpkgsRev ? null }:

let
  pins = if builtins.isAttrs dvilosAppsPins then dvilosAppsPins else { };
  defaultPin = pins.nixpkgs or null;
  holds = if builtins.isAttrs (pins.holds or null) then pins.holds else { };

  isValidPin =
    pin:
    builtins.isAttrs pin
    && builtins.isString (pin.rev or null)
    && builtins.stringLength pin.rev == 40
    && builtins.isString (pin.sha256 or null)
    && pin.sha256 != "";

  needsFetch =
    pin:
    isValidPin pin && (baseNixpkgsRev == null || pin.rev != baseNixpkgsRev);

  allPins =
    (lib.optional (needsFetch defaultPin) defaultPin)
    ++ (lib.filter needsFetch (builtins.attrValues holds));

  uniquePinsByRev = builtins.foldl' (
    acc: pin:
    if builtins.hasAttr pin.rev acc then acc else acc // { ${pin.rev} = pin; }
  ) { } allPins;

  importPinned =
    pin:
    import (builtins.fetchTarball {
      url = "https://github.com/NixOS/nixpkgs/archive/${pin.rev}.tar.gz";
      sha256 = pin.sha256;
    }) {
      system = pkgs.stdenv.hostPlatform.system;
      config = pkgs.config;
    };

  pkgsByRev = builtins.mapAttrs (_rev: importPinned) uniquePinsByRev;

  resolvePin =
    pin:
    if needsFetch pin then pkgsByRev.${pin.rev} else pkgs;

  defaultAppsPkgs = resolvePin defaultPin;

  pkgsFor =
    key:
    let
      hold = holds.${key} or null;
    in
    if isValidPin hold then resolvePin hold else defaultAppsPkgs;
in
{
  inherit defaultAppsPkgs pkgsFor;
}
