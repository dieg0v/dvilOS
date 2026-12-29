{ lib, pkgs, ... }:

let
  plymouthSpinner = "${pkgs.plymouth}/share/plymouth/themes/spinner";

  # Two-step theme: solid #45596e background, dvilOS logo as the centered
  # watermark, and the spinner animation below it. Two-step is used instead of
  # a script theme because it is built into Plymouth, needs no extra plugin,
  # and draws the disk password dialog itself.
  dvilosPlymouthTheme = pkgs.runCommand "dvilos-plymouth-theme" {
    nativeBuildInputs = [ pkgs.librsvg pkgs.imagemagick ];
  } ''
    theme=$out/share/plymouth/themes/dvilos
    mkdir -p $theme

    rsvg-convert -w 256 -h 256 ${../files/dvilos-logo.svg} -o $theme/watermark.png

    # Spinner frames and password dialog graphics from the upstream spinner theme.
    for f in ${plymouthSpinner}/throbber-*.png; do
      magick $f -filter point -resize 48x48 $theme/$(basename $f)
    done
    cp ${plymouthSpinner}/{bullet,entry,lock,capslock}.png $theme/

    cat > $theme/dvilos.plymouth <<THEME
    [Plymouth Theme]
    Name=dvilOS
    Description=dvilOS boot splash
    ModuleName=two-step

    [two-step]
    ImageDir=$theme
    BackgroundStartColor=0x45596e
    BackgroundEndColor=0x45596e
    WatermarkHorizontalAlignment=.5
    WatermarkVerticalAlignment=.44
    HorizontalAlignment=.5
    VerticalAlignment=.66
    DialogHorizontalAlignment=.5
    DialogVerticalAlignment=.66
    TitleHorizontalAlignment=.5
    TitleVerticalAlignment=.74
    Transition=none
    TransitionDuration=0.0
    MessageBelowAnimation=true
    ProgressBarBackgroundColor=0x3b4d60
    ProgressBarForegroundColor=0xffffff

    [boot-up]
    UseEndAnimation=false

    [shutdown]
    UseEndAnimation=false

    [reboot]
    UseEndAnimation=false
    THEME
    sed -i "s/^ *//" $theme/dvilos.plymouth
  '';
in
{
  # Hide kernel and service messages behind the splash.
  boot.consoleLogLevel = 3;
  boot.kernelParams = [
    "quiet"
    "udev.log_priority=3"
    "rd.udev.log_level=3"
    "systemd.show_status=false"
    "rd.systemd.show_status=false"
    "vt.global_cursor_default=0"
  ];

  # Graphics drivers in the initrd so Plymouth can draw early, before the
  # disk password prompt. simpledrm uses the UEFI framebuffer until the
  # native driver (i915 on Intel Macs, virtio_gpu in virtual machines) loads.
  boot.initrd.kernelModules = [
    "simpledrm"
    "i915"
    "virtio_gpu"
  ];

  boot.plymouth = {
    enable = true;
    theme = "dvilos";
    themePackages = [ dvilosPlymouthTheme ];
  };

  # Keep the splash on screen until SDDM takes over the display, instead of
  # clearing it to the text console first.
  systemd.services.plymouth-quit.serviceConfig.ExecStart = lib.mkForce [
    ""
    "-${lib.getExe' pkgs.plymouth "plymouth"} quit --retain-splash"
  ];
}
