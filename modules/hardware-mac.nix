{ config, lib, ... }:

{
  # Firmware for brcmfmac (including MacBook Pro 2017 A1708) and other Wi-Fi cards
  hardware.enableRedistributableFirmware = true;

  # Broadcom STA is unmaintained and has known vulnerabilities (CVE-2019-9501,
  # CVE-2019-9502). Allowed for BCM4360 Macs such as the MacBook Air 2015.
  nixpkgs.config.allowInsecurePredicate = pkg: lib.getName pkg == "broadcom-sta";

  boot.extraModulePackages = [ config.boot.kernelPackages.broadcom_sta ];
  boot.kernelModules = [ "wl" ];

  # Keep brcmfmac available for newer Broadcom cards.
  boot.blacklistedKernelModules = [ "b43" "bcma" "ssb" "brcmsmac" ];

  # Apple FaceTime HD webcam (Broadcom 1570), including its firmware.
  hardware.facetimehd.enable = true;

  # Bluetooth enabled by default; Plasma 6 adds BlueDevil automatically.
  hardware.bluetooth.enable = true;
  hardware.bluetooth.powerOnBoot = true;
}
