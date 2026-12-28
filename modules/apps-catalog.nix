# Selectable applications. The installer, modules/apps.nix and the initial
# Crystal Dock launchers are all generated from this catalog.
[
  {
    name = "Navegadores";
    apps = [
      { id = "firefox"; label = "Firefox"; keys = [ ]; dock = "firefox"; }
      { id = "chrome"; label = "Google Chrome"; keys = [ "google-chrome" ]; }
    ];
  }
  {
    name = "Desarrollo e IA";
    apps = [
      { id = "cursor"; label = "Cursor"; keys = [ "code-cursor" ]; dock = "cursor"; }
      { id = "zed"; label = "Zed"; keys = [ "zed" ]; dock = "dev.zed.zed"; }
      { id = "grok-bot"; label = "Grok Bot"; keys = [ "grok-bot" ]; }
    ];
  }
  {
    name = "Docker";
    apps = [
      { id = "docker"; label = "Docker (incluye Docker Compose y lazydocker)"; keys = [ "docker-compose" "lazydocker" ]; }
    ];
  }
  {
    name = "Git, FTP, bases de datos y API";
    apps = [
      { id = "gitnuro"; label = "Gitnuro"; keys = [ "gitnuro" ]; }
      { id = "filezilla"; label = "FileZilla"; keys = [ "filezilla" ]; }
      { id = "beekeeper-studio"; label = "Beekeeper Studio"; keys = [ "beekeeper-studio" ]; }
      { id = "postman"; label = "Postman"; keys = [ "postman" ]; }
    ];
  }
  {
    name = "Comunicación y calendario";
    apps = [
      { id = "telegram"; label = "Telegram"; keys = [ "telegram-desktop" ]; }
      { id = "thunderbird"; label = "Thunderbird"; keys = [ "thunderbird" ]; dock = "thunderbird"; }
    ];
  }
  {
    name = "Ofimática y utilidades";
    apps = [
      { id = "libreoffice"; label = "LibreOffice (incluye corrector ortográfico en español)"; keys = [ "libreoffice-qt6" "hunspell" "hunspell-es" ]; }
      { id = "kde-utilities"; label = "Utilidades KDE (Okular, Gwenview, Kate, KCalc y Ark)"; keys = [ "okular" "gwenview" "kate" "kcalc" "ark" ]; }
    ];
  }
  {
    name = "Descargas";
    apps = [
      { id = "motrix"; label = "Motrix"; keys = [ "motrix" ]; }
    ];
  }
  {
    name = "Copias de seguridad";
    apps = [
      { id = "vorta"; label = "Vorta (incluye BorgBackup)"; keys = [ "vorta" "borgbackup" ]; }
    ];
  }
  {
    name = "Multimedia";
    apps = [
      { id = "spotify"; label = "Spotify"; keys = [ "spotify" ]; }
      { id = "vlc"; label = "VLC"; keys = [ "vlc" ]; }
    ];
  }
  {
    name = "Virtualización";
    apps = [
      { id = "virt-manager"; label = "Virt-Manager (QEMU/KVM, TPM virtual y redirección USB)"; keys = [ ]; }
    ];
  }
  {
    name = "Firma electrónica";
    apps = [
      { id = "autofirma"; label = "AutoFirma y Configurador FNMT (integrados con Firefox)"; keys = [ ]; }
    ];
  }
]
