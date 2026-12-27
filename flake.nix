{
  description = "dvilOS - NixOS Flake configuration";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

    home-manager = {
      url = "github:nix-community/home-manager";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    plasma-manager = {
      url = "github:nix-community/plasma-manager";
      inputs.nixpkgs.follows = "nixpkgs";
      inputs.home-manager.follows = "home-manager";
    };

    xremap-flake = {
      url = "github:xremap/nix-flake";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    autofirma-nix.url = "github:nix-community/autofirma-nix";
  };

  outputs = { self, nixpkgs, home-manager, plasma-manager, xremap-flake, autofirma-nix, ... }:
  let
    defaultLocal = {
      hostname = "dvilOS";
      username = "user";
      fullName = "User";
      authorizedKeys = [ ];
      timezone = "Europe/Madrid";
      locale = "es_ES.UTF-8";
      keymap = "es";
    };

    localPath = /etc/dvilos/local.nix;
    dvilosLocal = defaultLocal // (
      if builtins.pathExists localPath then import localPath else { }
    );

    hardwarePath = /etc/dvilos/hardware-configuration.nix;
    hardwareModule =
      if builtins.pathExists hardwarePath
      then hardwarePath
      else ./hardware-configuration.nix;
  in
  {
    nixosConfigurations.dvilOS = nixpkgs.lib.nixosSystem {
      system = "x86_64-linux";
      specialArgs = { inherit autofirma-nix dvilosLocal; };
      modules = [
        hardwareModule
        ./configuration.nix
        xremap-flake.nixosModules.default
        autofirma-nix.nixosModules.default
        home-manager.nixosModules.home-manager
        {
          home-manager.useGlobalPkgs = true;
          home-manager.useUserPackages = true;
          home-manager.backupFileExtension = "backup";
          home-manager.extraSpecialArgs = { inherit dvilosLocal; };
          home-manager.sharedModules = [ plasma-manager.homeModules.plasma-manager ];
          home-manager.users.${dvilosLocal.username} = import ./home.nix;
        }
      ];
    };
  };
}
