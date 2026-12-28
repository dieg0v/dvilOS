# Full installation profile. The installer displays this list, and
# modules/apps.nix installs exactly the packages listed here.
[
  {
    name = "Navegadores";
    apps = [
      { key = "google-chrome"; label = "Google Chrome"; }
    ];
  }
  {
    name = "Desarrollo e IA";
    apps = [
      { key = "code-cursor"; label = "Cursor"; }
      { key = "zed"; label = "Zed"; }
      { key = "grok-bot"; label = "Grok Bot"; }
    ];
  }
  {
    name = "Docker";
    apps = [
      { label = "Docker"; }
      { key = "docker-compose"; label = "Docker Compose"; }
      { key = "lazydocker"; label = "lazydocker"; }
    ];
  }
  {
    name = "Git, FTP, bases de datos y API";
    apps = [
      { key = "gitnuro"; label = "Gitnuro"; }
      { key = "filezilla"; label = "FileZilla"; }
      { key = "beekeeper-studio"; label = "Beekeeper Studio"; }
      { key = "postman"; label = "Postman"; }
    ];
  }
  {
    name = "Comunicación y calendario";
    apps = [
      { key = "telegram-desktop"; label = "Telegram"; }
      { key = "thunderbird"; label = "Thunderbird"; }
    ];
  }
  {
    name = "Ofimática y utilidades";
    apps = [
      { key = "libreoffice-qt6"; label = "LibreOffice"; }
      { key = "hunspell"; label = "Corrector ortográfico en español"; }
      { key = "hunspell-es"; label = null; }
      { key = "okular"; label = "Okular"; }
      { key = "gwenview"; label = "Gwenview"; }
      { key = "kate"; label = "Kate"; }
      { key = "kcalc"; label = "KCalc"; }
      { key = "ark"; label = "Ark"; }
    ];
  }
  {
    name = "Descargas";
    apps = [
      { key = "motrix"; label = "Motrix"; }
    ];
  }
  {
    name = "Copias de seguridad";
    apps = [
      { key = "vorta"; label = "Vorta"; }
      { key = "borgbackup"; label = "BorgBackup"; }
    ];
  }
  {
    name = "Multimedia";
    apps = [
      { key = "spotify"; label = "Spotify"; }
      { key = "vlc"; label = "VLC"; }
    ];
  }
  {
    name = "Virtualización";
    apps = [
      { label = "Virt-Manager (QEMU/KVM, TPM virtual y redirección USB)"; }
    ];
  }
  {
    name = "Firma electrónica";
    apps = [
      { label = "AutoFirma"; }
      { label = "Configurador FNMT (ambos integrados con Firefox)"; }
    ];
  }
]
