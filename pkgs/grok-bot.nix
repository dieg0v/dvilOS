{
  lib,
  stdenv,
  fetchurl,
  dpkg,
  autoPatchelfHook,
  makeWrapper,
  wrapGAppsHook3,
  alsa-lib,
  at-spi2-atk,
  at-spi2-core,
  atk,
  cairo,
  cups,
  dbus,
  expat,
  glib,
  gtk3,
  libGL,
  libappindicator-gtk3,
  libdrm,
  libgbm,
  libnotify,
  libsecret,
  libuuid,
  libx11,
  libxcb,
  libxcomposite,
  libxdamage,
  libxext,
  libxfixes,
  libxkbcommon,
  libxrandr,
  libxscrnsaver,
  libxshmfence,
  libxtst,
  nspr,
  nss,
  openssl,
  pango,
  systemd,
  vulkan-loader,
  xdg-utils,
  zlib,
}:

let
  runtimeLibs = [
    alsa-lib
    at-spi2-atk
    at-spi2-core
    atk
    cairo
    cups
    dbus
    expat
    glib
    gtk3
    libGL
    libappindicator-gtk3
    libdrm
    libgbm
    libnotify
    libsecret
    libuuid
    libx11
    libxcb
    libxcomposite
    libxdamage
    libxext
    libxfixes
    libxkbcommon
    libxrandr
    libxscrnsaver
    libxshmfence
    libxtst
    nspr
    nss
    openssl
    pango
    stdenv.cc.cc.lib
    systemd
    vulkan-loader
    zlib
  ];
in
stdenv.mkDerivation rec {
  pname = "grok-bot";
  version = "1.15.1";

  src = fetchurl {
    url = "https://downloads.cursor.com/grokbot/stable/09441e5c0e28313d0bb280cd4c7a2658e9d1916b/linux/x64/grok-bot_1.15.1_amd64.deb";
    hash = "sha256-tFzBNfhmYqe9VpAhNe1MFbMYOkgiaL0jUkzhJYYJ90A=";
  };

  nativeBuildInputs = [
    dpkg
    autoPatchelfHook
    makeWrapper
    wrapGAppsHook3
  ];

  buildInputs = runtimeLibs;

  dontWrapGApps = true;
  dontConfigure = true;
  dontBuild = true;

  unpackPhase = ''
    runHook preUnpack
    dpkg-deb -x "$src" .
    runHook postUnpack
  '';

  installPhase = ''
    runHook preInstall

    mkdir -p "$out/lib/grok-bot" "$out/bin" "$out/share"
    cp -r "opt/Grok Bot/"* "$out/lib/grok-bot/"
    cp -r usr/share/applications "$out/share/"
    cp -r usr/share/icons "$out/share/"

    substituteInPlace "$out/share/applications/grok-bot.desktop" \
      --replace-fail "Exec=grok-bot" "Exec=$out/bin/grok-bot"

    runHook postInstall
  '';

  preFixup = ''
    addAutoPatchelfSearchPath "$out/lib/grok-bot"
  '';

  postFixup = ''
    makeWrapper "$out/lib/grok-bot/grok-bot" "$out/bin/grok-bot" \
      "''${gappsWrapperArgs[@]}" \
      --prefix PATH : "${lib.makeBinPath [ xdg-utils ]}" \
      --prefix LD_LIBRARY_PATH : "${lib.makeLibraryPath runtimeLibs}:$out/lib/grok-bot" \
      --add-flags "--ozone-platform-hint=auto"
  '';

  meta = with lib; {
    description = "Grok Bot desktop agent";
    homepage = "https://x.ai/bot";
    license = licenses.unfree;
    platforms = [ "x86_64-linux" ];
    mainProgram = "grok-bot";
  };
}
