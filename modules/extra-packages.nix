{ lib, pkgs, dvilosLocal, dvilosAppsPins ? { }, baseNixpkgsRev ? null, ... }:

let
  appsPins = import ./apps-pins.nix { inherit lib pkgs dvilosAppsPins baseNixpkgsRev; };
  names = dvilosLocal.extraPackages or [ ];

  resolve =
    name:
    let
      valid =
        builtins.isString name
        && builtins.match "[A-Za-z0-9_+'-]+([.][A-Za-z0-9_+'-]+)*" name != null;
      targetPkgs = appsPins.pkgsFor "package:${name}";
      pkg = lib.attrByPath (lib.splitString "." name) null targetPkgs;
    in
    if !valid then
      throw "extraPackages in /etc/dvilos/local.nix must contain Nixpkgs attribute names such as \"gimp\" or \"kdePackages.kdenlive\"."
    else if pkg == null then
      throw ("Unknown package in extraPackages (/etc/dvilos/local.nix): " + name)
    else if !(lib.isDerivation pkg) then
      throw ("extraPackages entry in /etc/dvilos/local.nix is not a package: " + name)
    else pkg;
in
{
  environment.systemPackages =
    if builtins.isList names then map resolve (lib.unique names)
    else throw "extraPackages in /etc/dvilos/local.nix must be a list of package attribute names.";
}
