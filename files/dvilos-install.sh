#!/usr/bin/env bash
set -Eeuo pipefail

if [[ ${EUID:-$(id -u)} -ne 0 ]]; then
  exec sudo -- "$0" "$@"
fi

umask 022
export PATH="/run/wrappers/bin:/run/current-system/sw/bin:$PATH"
export GIT_TERMINAL_PROMPT=0

REPO_URL="https://github.com/dieg0v/dvilOS.git"
RED=$'\033[1;31m'
BOLD=$'\033[1m'
RESET=$'\033[0m'

LOCAL_BOUND=0
CREATED_LOCAL_DIR=0
INSTALL_STARTED=0
PASSWORD=""
LUKS_PASSPHRASE=""
ENCRYPT=0
CRYPT_OPENED=0
INCLUDE_APPS=true
APP_IDS=()
APP_CATEGORIES=()
APP_LABELS=()
APP_CHECKED=()
SELECTED_APPS=()
CHECKLIST_ACTIVE=0
CHECKLIST_STTY=""
CHECKLIST_CURSOR=0
CHECKLIST_START=0
CHECKLIST_CANCELLED=0
CHECKLIST_KEY=""
CHECKLIST_COLS=80

die() {
  printf '\n%sError:%s %s\n' "$RED" "$RESET" "$*" >&2
  exit 1
}

cleanup() {
  local rc=$?
  trap - EXIT ERR INT TERM
  if declare -F restore_checklist_terminal >/dev/null; then
    restore_checklist_terminal
  fi
  PASSWORD=""
  LUKS_PASSPHRASE=""
  if [[ $LOCAL_BOUND -eq 1 ]]; then
    umount /etc/dvilos || umount -l /etc/dvilos || true
  fi
  if [[ $CREATED_LOCAL_DIR -eq 1 ]]; then
    rmdir /etc/dvilos 2>/dev/null || true
  fi
  if [[ $CRYPT_OPENED -eq 1 ]]; then
    sync || true
    if mountpoint -q /mnt; then
      umount -R /mnt || true
    fi
    close_cryptroot || printf 'Aviso: no se pudo cerrar el volumen cifrado /dev/mapper/cryptroot.\n' >&2
  fi
  if [[ $rc -ne 0 ]]; then
    if [[ $INSTALL_STARTED -eq 1 ]]; then
      printf '\n%sLa instalación no se ha completado.%s Puedes volver a ejecutar «Instalar dvilOS».\n' "$RED" "$RESET" >&2
    fi
    if [[ -t 0 ]]; then
      read -r -p "Pulsa Intro para cerrar el instalador..." _ || true
    fi
  fi
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

ask() {
  local __var=$1 __prompt=$2 __default=${3-} __answer
  if [[ -n $__default ]]; then
    printf '%s [%s]: ' "$__prompt" "$__default"
  else
    printf '%s: ' "$__prompt"
  fi
  IFS= read -r __answer || die "Se ha cerrado la entrada. Instalación cancelada."
  if [[ -z $__answer && -n $__default ]]; then
    __answer=$__default
  fi
  printf -v "$__var" '%s' "$__answer"
}

close_cryptroot() {
  local attempt
  for attempt in 1 2 3 4 5; do
    if cryptsetup close cryptroot; then
      CRYPT_OPENED=0
      return 0
    fi
    sleep 1
  done
  return 1
}

load_app_catalog() {
  local list="${DVILOS_APP_LIST:-}" script_dir catalog data id category label
  if [[ -n $list && -r $list ]]; then
    data=$(cat -- "$list")
  else
    script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
    catalog="$script_dir/modules/apps-catalog.nix"
    if [[ -r $catalog ]] && command -v nix >/dev/null 2>&1; then
      data=$(DVILOS_CATALOG="$catalog" nix eval --impure --raw --expr '
        let
          catalog = import (builtins.getEnv "DVILOS_CATALOG");
          join = builtins.concatStringsSep "";
        in join (map (c: join (map (a: a.id + "|" + c.name + "|" + a.label + "\n") c.apps)) catalog)
      ') || die "No se pudo leer la lista de aplicaciones."
    else
      die "No se encuentra la lista de aplicaciones."
    fi
  fi

  APP_IDS=()
  APP_CATEGORIES=()
  APP_LABELS=()
  APP_CHECKED=()
  while IFS='|' read -r id category label; do
    [[ -n $id ]] || continue
    [[ $id =~ ^[a-z0-9][a-z0-9-]*$ && -n $category && -n $label ]] \
      || die "La lista de aplicaciones no es válida."
    APP_IDS+=("$id")
    APP_CATEGORIES+=("$category")
    APP_LABELS+=("$label")
    APP_CHECKED+=(1)
  done <<< "$data"
  [[ ${#APP_IDS[@]} -gt 0 ]] || die "La lista de aplicaciones está vacía."
}

restore_checklist_terminal() {
  if [[ ${CHECKLIST_ACTIVE:-0} -eq 1 ]]; then
    CHECKLIST_ACTIVE=0
    stty "$CHECKLIST_STTY" 2>/dev/null || true
    printf '\033[0m\033[?25h\033[?1049l'
  fi
}

read_checklist_key() {
  local c seq
  CHECKLIST_KEY=""
  IFS= read -rsn1 -d '' c || return 1
  if [[ $c == $'\033' ]]; then
    c=""
    if ! IFS= read -rsn1 -d '' -t 0.3 c; then
      CHECKLIST_KEY=ESC
      return 0
    fi
    if [[ $c == '[' || $c == O ]]; then
      seq=""
      while IFS= read -rsn1 -d '' -t 0.3 c; do
        seq+=$c
        if [[ $c == [A-Za-z~] ]]; then
          break
        fi
      done
      case "$seq" in
        A) CHECKLIST_KEY=UP ;;
        B) CHECKLIST_KEY=DOWN ;;
        '5~') CHECKLIST_KEY=PGUP ;;
        '6~') CHECKLIST_KEY=PGDN ;;
        H|'1~'|'7~') CHECKLIST_KEY=HOME ;;
        F|'4~'|'8~') CHECKLIST_KEY=END ;;
        *) CHECKLIST_KEY=OTHER ;;
      esac
    else
      CHECKLIST_KEY=OTHER
    fi
    return 0
  fi
  CHECKLIST_KEY=$c
}

checklist_line() {
  local text=$1 style=${2-} width=$((CHECKLIST_COLS - 1))
  (( width > 0 )) || width=1
  if (( ${#text} > width )); then
    text=${text:0:width}
  fi
  printf '%s%s\033[0m\033[K\n' "$style" "$text"
}

render_checklist() {
  local rows cols i count=0 current_line=0 start end available
  local -a lines=() kinds=()
  local mark prefix position=""

  rows=24
  cols=80
  read -r rows cols < <(stty size 2>/dev/null || printf '24 80\n') || true
  [[ $rows =~ ^[0-9]+$ ]] && (( rows > 0 )) || rows=24
  [[ $cols =~ ^[0-9]+$ ]] && (( cols > 0 )) || cols=80
  CHECKLIST_COLS=$cols

  for ((i = 0; i < ${#APP_IDS[@]}; i++)); do
    if (( i == 0 )) || [[ ${APP_CATEGORIES[i]} != "${APP_CATEGORIES[i-1]}" ]]; then
      lines+=("${APP_CATEGORIES[i]}")
      kinds+=(category)
    fi
    if [[ ${APP_CHECKED[i]} == 1 ]]; then
      mark='[x]'
      count=$((count + 1))
    else
      mark='[ ]'
    fi
    if (( i == CHECKLIST_CURSOR )); then
      prefix='>'
      current_line=${#lines[@]}
      kinds+=(current)
    else
      prefix=' '
      kinds+=(item)
    fi
    lines+=("$prefix $mark ${APP_LABELS[i]}")
  done

  available=$((rows - 11))
  (( available >= 3 )) || available=3

  start=$CHECKLIST_START
  if (( current_line < start )); then
    start=$current_line
  fi
  # Keep the category heading visible when its first application is selected.
  if (( current_line > 0 )) && [[ ${kinds[current_line-1]} == category ]] && (( current_line - 1 < start )); then
    start=$((current_line - 1))
  fi
  if (( current_line >= start + available )); then
    start=$((current_line - available + 1))
  fi
  if (( start > ${#lines[@]} - available )); then
    start=$((${#lines[@]} - available))
  fi
  (( start >= 0 )) || start=0
  CHECKLIST_START=$start
  end=$((start + available))
  (( end <= ${#lines[@]} )) || end=${#lines[@]}

  printf '\033[H'
  checklist_line "=== Elige las aplicaciones que quieres instalar ===" "$BOLD"
  checklist_line "  ↑ / ↓    Moverte por la lista"
  checklist_line "  Espacio  Marcar [x] o desmarcar [ ]"
  checklist_line "  A        Marcar o desmarcar todas"
  checklist_line "  Enter    Confirmar la selección"
  checklist_line "  Q / Esc  Volver atrás"
  checklist_line "Firefox y las herramientas básicas se instalan siempre."
  checklist_line ""
  for ((i = start; i < end; i++)); do
    case "${kinds[i]}" in
      category) checklist_line "${lines[i]}" "$BOLD" ;;
      current) checklist_line "${lines[i]}" $'\033[7m' ;;
      *) checklist_line "${lines[i]}" ;;
    esac
  done
  for ((i = end - start; i < available; i++)); do
    checklist_line ""
  done
  if (( start > 0 || end < ${#lines[@]} )); then
    position=" — usa las flechas para ver más"
  fi
  checklist_line ""
  checklist_line "Seleccionadas: $count de ${#APP_IDS[@]}$position"
  printf '\033[J'
}

select_apps() {
  local i count last target
  if [[ ! -t 0 || ! -t 1 ]]; then
    die "La selección de aplicaciones requiere una terminal interactiva."
  fi
  [[ ${#APP_IDS[@]} -gt 0 ]] || load_app_catalog

  CHECKLIST_STTY=$(stty -g) || die "No se pudo preparar la terminal."
  CHECKLIST_ACTIVE=1
  stty -echo -icanon -icrnl min 1 time 0
  printf '\033[?1049h\033[?25l\033[2J\033[H'
  last=$((${#APP_IDS[@]} - 1))
  CHECKLIST_CANCELLED=0

  while true; do
    render_checklist
    if ! read_checklist_key; then
      restore_checklist_terminal
      die "Se ha cerrado la entrada. Instalación cancelada."
    fi
    case "$CHECKLIST_KEY" in
      UP)
        if (( CHECKLIST_CURSOR > 0 )); then
          CHECKLIST_CURSOR=$((CHECKLIST_CURSOR - 1))
        else
          CHECKLIST_CURSOR=$last
        fi
        ;;
      DOWN)
        if (( CHECKLIST_CURSOR < last )); then
          CHECKLIST_CURSOR=$((CHECKLIST_CURSOR + 1))
        else
          CHECKLIST_CURSOR=0
        fi
        ;;
      PGUP)
        CHECKLIST_CURSOR=$((CHECKLIST_CURSOR - 5))
        (( CHECKLIST_CURSOR >= 0 )) || CHECKLIST_CURSOR=0
        ;;
      PGDN)
        CHECKLIST_CURSOR=$((CHECKLIST_CURSOR + 5))
        (( CHECKLIST_CURSOR <= last )) || CHECKLIST_CURSOR=$last
        ;;
      HOME) CHECKLIST_CURSOR=0 ;;
      END) CHECKLIST_CURSOR=$last ;;
      ' ')
        if [[ ${APP_CHECKED[CHECKLIST_CURSOR]} == 1 ]]; then
          APP_CHECKED[CHECKLIST_CURSOR]=0
        else
          APP_CHECKED[CHECKLIST_CURSOR]=1
        fi
        ;;
      a|A)
        count=0
        for ((i = 0; i <= last; i++)); do
          if [[ ${APP_CHECKED[i]} == 1 ]]; then
            count=$((count + 1))
          fi
        done
        if (( count == ${#APP_IDS[@]} )); then
          target=0
        else
          target=1
        fi
        for ((i = 0; i <= last; i++)); do
          APP_CHECKED[i]=$target
        done
        ;;
      ''|$'\n'|$'\r') break ;;
      q|Q|ESC)
        CHECKLIST_CANCELLED=1
        break
        ;;
    esac
  done
  restore_checklist_terminal
}

set_base_profile() {
  INCLUDE_APPS=false
  SELECTED_APPS=()
  PROFILE_NAME="Base (ligera, sin suite completa de apps)"
}

show_selected_apps() {
  local i
  printf '\n%s=== Aplicaciones seleccionadas (%s de %s) ===%s\n\n' \
    "$BOLD" "${#SELECTED_APPS[@]}" "${#APP_IDS[@]}" "$RESET"
  printf '  Incluye siempre el escritorio dvilOS, Firefox y las herramientas básicas.\n'
  if (( ${#SELECTED_APPS[@]} == 0 )); then
    printf '  No has seleccionado aplicaciones adicionales: se usará la instalación base.\n'
  else
    for ((i = 0; i < ${#APP_IDS[@]}; i++)); do
      if [[ ${APP_CHECKED[i]} == 1 ]]; then
        printf '  [x] %s\n' "${APP_LABELS[i]}"
      fi
    done
  fi
  printf '\n'
}

choose_profile() {
  local profile confirm_apps i action
  while true; do
    printf '\n%s=== Tipo de instalación ===%s\n\n' "$BOLD" "$RESET"
    cat <<'MENU'
  1) Instalación base (ligera, sin suite completa de apps)
     Incluye el escritorio dvilOS, Firefox, Ghostty, Dolphin, Fuzzel,
     Crystal Dock, Wi-Fi/Bluetooth, el actualizador y herramientas básicas
     de terminal. Es el mismo entorno que estás probando en el Live.
     Se instala más rápido y ocupa menos espacio en disco.

  2) Instalación con apps (personalizable)
     Incluye todo lo anterior y además las aplicaciones que elijas:
     desarrollo, comunicación, ofimática, multimedia, copias de seguridad,
     firma electrónica y virtualización. Todas aparecen marcadas y puedes
     desmarcar las que no quieras. Cuantas más elijas, más tiempo y espacio
     necesitará la instalación.

MENU
    ask profile "Elige el tipo de instalación (1 o 2)"
    case "$profile" in
      1)
        set_base_profile
        return 0
        ;;
      2)
        while true; do
          select_apps
          if (( CHECKLIST_CANCELLED == 1 )); then
            break
          fi
          SELECTED_APPS=()
          for ((i = 0; i < ${#APP_IDS[@]}; i++)); do
            if [[ ${APP_CHECKED[i]} == 1 ]]; then
              SELECTED_APPS+=("${APP_IDS[i]}")
            fi
          done
          show_selected_apps
          action=""
          while [[ -z $action ]]; do
            ask confirm_apps "1) Confirmar selección, 2) Modificar selección, 3) Volver atrás" "1"
            case "$confirm_apps" in
              1|2|3) action=$confirm_apps ;;
              *) printf 'Selección no válida. Escribe 1, 2 o 3.\n' ;;
            esac
          done
          if [[ $action == 1 ]]; then
            if (( ${#SELECTED_APPS[@]} == 0 )); then
              set_base_profile
            elif (( ${#SELECTED_APPS[@]} == ${#APP_IDS[@]} )); then
              INCLUDE_APPS=true
              PROFILE_NAME="Con apps (todas: ${#SELECTED_APPS[@]})"
            else
              INCLUDE_APPS=true
              PROFILE_NAME="Con apps (personalizada: ${#SELECTED_APPS[@]} de ${#APP_IDS[@]})"
            fi
            return 0
          fi
          if [[ $action == 3 ]]; then
            break
          fi
        done
        ;;
      *) printf 'Selección no válida. Escribe 1 o 2.\n' ;;
    esac
  done
}

selected_apps_nix() {
  local id
  if (( ${#SELECTED_APPS[@]} == 0 )); then
    printf '[ ]'
    return 0
  fi
  printf '[\n'
  for id in "${SELECTED_APPS[@]}"; do
    printf '    "%s"\n' "$id"
  done
  printf '  ]'
}

choose_encryption() {
  local answer repeat
  printf '\n%s=== Cifrado del disco ===%s\n\n' "$BOLD" "$RESET"
  cat <<'MENU'
El cifrado LUKS2 protege tus datos si pierdes el equipo o te lo roban,
de forma similar a FileVault en macOS. Tendrás que escribir una contraseña
de cifrado cada vez que enciendas el equipo, antes de que arranque dvilOS.
Si olvidas esa contraseña, no podrás recuperar los datos del disco.
La partición de arranque EFI no se cifra.

MENU
  while true; do
    ask answer "¿Quieres cifrar el disco con LUKS2? (S/n)" "S"
    case "$answer" in
      s|S|si|SI|Si|sí|Sí|y|Y|yes)
        ENCRYPT=1
        break
        ;;
      n|N|no|NO|No)
        ENCRYPT=0
        LUKS_PASSPHRASE=""
        return 0
        ;;
      *) printf 'Respuesta no válida. Escribe S para cifrar o n para no cifrar.\n' ;;
    esac
  done

  command -v cryptsetup >/dev/null 2>&1 || die "No se encuentra cryptsetup. No se ha modificado ningún disco."
  if [[ -e /dev/mapper/cryptroot ]]; then
    die "Ya existe un volumen abierto llamado cryptroot. Reinicia la sesión Live e inténtalo de nuevo."
  fi

  printf '\nLa contraseña de cifrado es independiente de la contraseña de tu usuario.\n'
  printf 'Al arrancar, se usará la distribución de teclado que has elegido: %s.\n' "$KEYMAP"
  while true; do
    printf 'Contraseña de cifrado: '
    IFS= read -rs LUKS_PASSPHRASE || die "Se ha cerrado la entrada. Instalación cancelada."
    printf '\nContraseña de cifrado (repetir): '
    IFS= read -rs repeat || die "Se ha cerrado la entrada. Instalación cancelada."
    printf '\n'
    if [[ -z $LUKS_PASSPHRASE ]]; then
      printf 'La contraseña de cifrado no puede estar vacía.\n'
    elif [[ $LUKS_PASSPHRASE != "$repeat" ]]; then
      printf 'Las contraseñas de cifrado no coinciden. Inténtalo de nuevo.\n'
    else
      break
    fi
  done
  repeat=""
}

create_root_filesystem() {
  ROOT_FS="$ROOT_PART"
  if [[ $ENCRYPT -eq 1 ]]; then
    printf 'Creando el volumen cifrado LUKS2...\n'
    printf '%s' "$LUKS_PASSPHRASE" | cryptsetup luksFormat --type luks2 --batch-mode --key-file=- "$ROOT_PART"
    printf '%s' "$LUKS_PASSPHRASE" | cryptsetup open --key-file=- "$ROOT_PART" cryptroot
    CRYPT_OPENED=1
    LUKS_PASSPHRASE=""
    ROOT_FS=/dev/mapper/cryptroot
  fi
  mkfs.ext4 -F -L dvilOS "$ROOT_FS"
}

has_control_chars() {
  [[ $1 =~ [[:cntrl:]] ]]
}

nix_string() {
  local s=$1
  s=${s//\\/\\\\}
  s=${s//\"/\\\"}
  s=${s//\$/\\\$}
  printf '"%s"' "$s"
}

partition_path() {
  local disk=$1 number=$2
  if [[ $disk =~ [0-9]$ ]]; then
    printf '%s' "${disk}p${number}"
  else
    printf '%s' "${disk}${number}"
  fi
}

declare -A PROTECTED=()

protect_device() {
  local src=$1 dev backing backing_src
  [[ -n $src ]] || return 0
  src=${src%%\[*}
  [[ -b $src ]] || return 0
  src=$(readlink -f "$src")

  while IFS= read -r dev; do
    [[ -n $dev ]] || continue
    [[ -z ${PROTECTED[$dev]+x} ]] || continue
    PROTECTED["$dev"]=1
    if [[ $dev == /dev/loop* ]]; then
      backing=$(losetup --noheadings --output BACK-FILE "$dev" 2>/dev/null || true)
      if [[ -n $backing && -e $backing ]]; then
        backing_src=$(findmnt -n -o SOURCE --target "$backing" 2>/dev/null | head -n1 || true)
        protect_device "$backing_src"
      fi
    fi
  done < <(lsblk -snrpo NAME "$src" 2>/dev/null || true)
}

detect_protected_disks() {
  local mp src label dev
  for mp in /iso /iso-root / /nix/store; do
    while IFS= read -r src; do
      protect_device "$src"
    done < <(findmnt -rn -M "$mp" -o SOURCE 2>/dev/null || true)
  done

  for label in /dev/disk/by-label/DVILOS_LIVE; do
    if [[ -b $label ]]; then
      protect_device "$label"
    fi
  done

  while IFS= read -r dev; do
    [[ -n $dev ]] || continue
    protect_device "$dev"
  done < <(blkid -t LABEL=DVILOS_LIVE -o device 2>/dev/null || true)
}

is_protected() {
  local disk=$1 dev
  [[ -z ${PROTECTED[$disk]+x} ]] || return 0
  while IFS= read -r dev; do
    [[ -n $dev ]] || continue
    [[ -z ${PROTECTED[$dev]+x} ]] || return 0
  done < <(lsblk -nrpo NAME "$disk" 2>/dev/null || true)
  return 1
}

valid_timezone() {
  local tz=$1 dir
  [[ $tz =~ ^[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+)*$ ]] || return 1
  for dir in /etc/zoneinfo /run/current-system/sw/share/zoneinfo "${DVILOS_ZONEINFO:-}"; do
    [[ -n $dir && -f $dir/$tz ]] || continue
    if [[ $(head -c 4 "$dir/$tz" 2>/dev/null || true) == TZif ]]; then
      return 0
    fi
  done
  return 1
}

valid_locale() {
  local loc=$1 file="${DVILOS_LOCALES:-/run/current-system/sw/share/i18n/SUPPORTED}"
  [[ $loc =~ ^[a-z]{2,3}_[A-Z]{2}\.UTF-8(@[A-Za-z0-9_-]+)?$ || $loc == C.UTF-8 ]] || return 1
  [[ $loc == C.UTF-8 ]] && return 0
  if [[ -f $file ]]; then
    tr ' ' '\n' < "$file" | sed 's/^SUPPORTED-LOCALES=//' | awk -v wanted="$loc" '{ if ($1 == wanted "/UTF-8") found=1 } END { exit !found }'
    return $?
  fi
  return 0
}

valid_keymap() {
  local km=$1 file
  [[ $km =~ ^[a-zA-Z0-9_-]+$ ]] || return 1
  for file in /etc/X11/xkb/rules/evdev.lst /run/current-system/sw/share/X11/xkb/rules/evdev.lst "${DVILOS_XKB_RULES:-}"; do
    if [[ -n $file && -f $file ]]; then
      awk -v wanted="$km" '
        /^! layout/ { layouts=1; next }
        /^!/ { layouts=0 }
        layouts && $1 == wanted { found=1 }
        END { exit !found }
      ' "$file"
      return $?
    fi
  done
  return 0
}

online() {
  curl -sf --max-time 5 https://github.com >/dev/null
}

unmount_target() {
  local dev swapdev mp i
  local -a devices=()
  mapfile -t devices < <(lsblk -nrpo NAME "$TARGET")

  while read -r swapdev _; do
    [[ $swapdev == Filename || -z $swapdev ]] && continue
    for dev in "${devices[@]}"; do
      if [[ $(readlink -f "$swapdev") == $(readlink -f "$dev") ]]; then
        swapoff "$swapdev"
      fi
    done
  done < /proc/swaps

  # Collect mounts across the whole disk so nested mounts (such as /mnt/boot)
  # are always unmounted before their parent mounts.
  while IFS= read -r mp; do
    [[ -n $mp ]] || continue
    mp=$(printf '%b' "$mp")
    umount -- "$mp" || die "No se pudo desmontar $mp. Cierra las aplicaciones que usen ese disco."
  done < <(
    for dev in "${devices[@]}"; do
      findmnt -rn --source "$dev" -o TARGET 2>/dev/null || true
    done | awk '{ print length, $0 }' | sort -rn | cut -d' ' -f2-
  )
}

printf '\n%s=== Instalador de dvilOS ===%s\n\n' "$BOLD" "$RESET"

[[ -d /sys/firmware/efi ]] || die "Este instalador requiere arrancar en modo UEFI. Reinicia el USB seleccionando EFI Boot."
mountpoint -q /iso || die "Ejecuta este instalador desde la sesión Live de dvilOS."

exec 9>/run/dvilos-install.lock
flock -n 9 || die "Ya hay otro instalador de dvilOS abierto."

if [[ -e /etc/dvilos || -L /etc/dvilos ]]; then
  if [[ -L /etc/dvilos || ! -d /etc/dvilos ]] || mountpoint -q /etc/dvilos || [[ -n $(ls -A /etc/dvilos) ]]; then
    die "/etc/dvilos ya existe en la sesión Live y no se puede usar temporalmente. Reinicia la sesión Live e inténtalo de nuevo."
  fi
fi

while ! online; do
  printf 'No hay conexión a Internet. Se necesita Internet para descargar e instalar dvilOS.\n'
  ask answer "¿Abrir nmtui para conectar con Wi-Fi? (S/n, q para salir)" "S"
  case "$answer" in
    q|Q) die "Instalación cancelada." ;;
    n|N) ;;
    *) nmtui || true ;;
  esac
done

if ! git ls-remote --exit-code "$REPO_URL" HEAD >/dev/null 2>&1; then
  die "No se puede acceder al repositorio de dvilOS en GitHub. Comprueba la conexión."
fi

detect_protected_disks

DISKS=()
printf '\nDiscos disponibles:\n'
while IFS= read -r line; do
  [[ -n $line ]] || continue
  dev=${line%% *}
  case "$dev" in
    /dev/loop*|/dev/sr*|/dev/ram*|/dev/zram*|/dev/fd*) continue ;;
  esac
  [[ $(lsblk -dn -o TYPE "$dev" 2>/dev/null) == disk ]] || continue
  [[ $(lsblk -dn -o RO "$dev" 2>/dev/null | tr -d ' ') == 0 ]] || continue
  if is_protected "$dev"; then
    continue
  fi
  DISKS+=("$dev")
  printf '  %d) %s\n' "${#DISKS[@]}" "$line"
done < <(lsblk -d -p -n -o NAME,SIZE,MODEL,TRAN)

[[ ${#DISKS[@]} -gt 0 ]] || die "No se ha encontrado ningún disco en el que instalar dvilOS."

while true; do
  ask choice "Selecciona el disco de destino (número o ruta /dev/...)"
  TARGET=""
  if [[ $choice =~ ^[0-9]+$ ]]; then
    if (( 10#$choice >= 1 && 10#$choice <= ${#DISKS[@]} )); then
      TARGET=${DISKS[$((10#$choice - 1))]}
    fi
  else
    for dev in "${DISKS[@]}"; do
      if [[ $choice == "$dev" ]]; then
        TARGET=$dev
      fi
    done
  fi
  if [[ -n $TARGET && -b $TARGET ]]; then
    break
  fi
  printf 'Selección no válida. Elige uno de los discos de la lista.\n'
done

DISK_SIZE=$(lsblk -bdn -o SIZE "$TARGET" | tr -d ' ')
if (( DISK_SIZE < 20 * 1024 * 1024 * 1024 )); then
  die "El disco seleccionado es demasiado pequeño. dvilOS necesita al menos 20 GiB."
fi
DISK_ID=$(lsblk -dn -o MAJ:MIN "$TARGET" | tr -d ' ')
printf '\n'
lsblk -p -o NAME,SIZE,FSTYPE,LABEL,MODEL "$TARGET" || true
printf '\n'

while true; do
  ask HOST_NAME "Nombre del equipo" "dvilOS"
  if [[ ${#HOST_NAME} -le 63 && $HOST_NAME =~ ^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?$ ]]; then
    break
  fi
  printf 'Nombre no válido. Usa letras, números y guiones (máximo 63 caracteres).\n'
done

while true; do
  ask USERNAME "Nombre de usuario (minúsculas)"
  if [[ ! $USERNAME =~ ^[a-z_][a-z0-9_-]*$ || ${#USERNAME} -gt 31 ]]; then
    printf 'Usuario no válido. Debe empezar por una letra minúscula o _ y contener solo a-z, 0-9, _ o -.\n'
    continue
  fi
  case "$USERNAME" in
    root|dvilos|nixos|nobody|users|wheel|daemon|bin|sys|adm|sudo)
      printf 'Ese nombre de usuario está reservado. Elige otro.\n'
      continue
      ;;
  esac
  existing_uid=$(getent passwd "$USERNAME" | cut -d: -f3 || true)
  if [[ -n $existing_uid && $existing_uid -lt 1000 ]] || getent group "$USERNAME" >/dev/null 2>&1; then
    printf 'Ese nombre está reservado por el sistema. Elige otro.\n'
    continue
  fi
  break
done

while true; do
  ask FULL_NAME "Nombre completo" "$USERNAME"
  if ! has_control_chars "$FULL_NAME" && [[ $FULL_NAME != *:* ]]; then
    break
  fi
  printf 'El nombre completo no puede contener dos puntos ni caracteres de control.\n'
done

while true; do
  printf 'Contraseña: '
  IFS= read -rs PASSWORD || die "Se ha cerrado la entrada."
  printf '\nContraseña (repetir): '
  IFS= read -rs PASSWORD2 || die "Se ha cerrado la entrada."
  printf '\n'
  if [[ -z $PASSWORD ]]; then
    printf 'La contraseña no puede estar vacía.\n'
  elif has_control_chars "$PASSWORD"; then
    printf 'La contraseña contiene caracteres no válidos.\n'
  elif [[ $PASSWORD != "$PASSWORD2" ]]; then
    printf 'Las contraseñas no coinciden. Inténtalo de nuevo.\n'
  else
    break
  fi
done
unset PASSWORD2

while true; do
  ask TIMEZONE "Zona horaria" "Europe/Madrid"
  valid_timezone "$TIMEZONE" && break
  printf 'Zona horaria no válida. Ejemplo: Europe/Madrid.\n'
done

while true; do
  ask LOCALE "Idioma y región" "es_ES.UTF-8"
  valid_locale "$LOCALE" && break
  printf 'Configuración regional no válida. Ejemplos: es_ES.UTF-8, en_US.UTF-8.\n'
done

while true; do
  ask KEYMAP "Distribución del teclado" "es"
  valid_keymap "$KEYMAP" && break
  printf 'Distribución no válida. Ejemplos: es, us, gb, latam, fr.\n'
done

choose_profile
choose_encryption

ISO_VERSION=${DVILOS_ISO_VERSION:-}
if [[ -z $ISO_VERSION && -r /etc/dvilos-version ]]; then
  ISO_VERSION=$(tr -d '[:space:]' </etc/dvilos-version)
fi

printf '\n%s=== Resumen de la instalación ===%s\n' "$BOLD" "$RESET"
printf 'Disco:             %s\n' "$(lsblk -d -p -n -o NAME,SIZE,MODEL,TRAN "$TARGET")"
printf 'Particiones:       GPT; EFI FAT32 de 512 MiB y sistema ext4\n'
printf 'Equipo:            %s\n' "$HOST_NAME"
printf 'Usuario:           %s\n' "$USERNAME"
printf 'Nombre completo:   %s\n' "$FULL_NAME"
printf 'Zona horaria:      %s\n' "$TIMEZONE"
printf 'Idioma y región:   %s\n' "$LOCALE"
printf 'Teclado:           %s\n' "$KEYMAP"
printf 'Versión:           dvilOS %s\n' "${ISO_VERSION:-desconocida}"
printf 'Tipo:              %s\n' "$PROFILE_NAME"
if [[ $ENCRYPT -eq 1 ]]; then
  printf 'Partición raíz:    ext4 cifrada con LUKS2 (contraseña en cada arranque)\n\n'
else
  printf 'Partición raíz:    ext4 sin cifrar\n\n'
fi
printf '%sATENCIÓN: SE BORRARÁN TODOS LOS DATOS DEL DISCO %s.%s\n' "$RED" "$TARGET" "$RESET"
printf '%sEsta acción es irreversible.%s\n\n' "$RED" "$RESET"

ask confirm "Escribe SI para borrar el disco e instalar dvilOS"
if [[ $confirm != "SI" ]]; then
  printf 'Instalación cancelada. No se ha modificado ningún disco.\n'
  exit 0
fi

# Recheck the selected device immediately before making changes.
detect_protected_disks
[[ -b $TARGET ]] || die "El disco seleccionado ya no está disponible."
[[ $(lsblk -dn -o TYPE "$TARGET") == disk ]] || die "El destino no es un disco completo."
[[ $(lsblk -dn -o MAJ:MIN "$TARGET" | tr -d ' ') == "$DISK_ID" ]] || die "El disco seleccionado ha cambiado."
if is_protected "$TARGET"; then
  die "No se puede instalar sobre el medio de arranque Live."
fi

# Do not disturb another filesystem mounted at /mnt.
if mountpoint -q /mnt; then
  mnt_src=$(findmnt -n -M /mnt -o SOURCE | head -n1)
  mnt_src=${mnt_src%%\[*}
  belongs=0
  while IFS= read -r dev; do
    if [[ -n $dev && $(readlink -f "$dev") == $(readlink -f "$mnt_src") ]]; then
      belongs=1
    fi
  done < <(lsblk -nrpo NAME "$TARGET")
  [[ $belongs -eq 1 ]] || die "/mnt está ocupado por otro sistema de archivos ($mnt_src). Desmóntalo antes de continuar."
fi

printf '\nPreparando el disco %s...\n' "$TARGET"
unmount_target
if mountpoint -q /mnt || findmnt -rn -R /mnt >/dev/null 2>&1; then
  die "/mnt sigue montado. No se ha borrado el disco."
fi

INSTALL_STARTED=1

# Remove old filesystem and partition signatures.
mapfile -t OLD_PARTS < <(lsblk -nrpo NAME,TYPE "$TARGET" | awk '$2 == "part" {print $1}')
for dev in "${OLD_PARTS[@]}"; do
  wipefs --all --force "$dev" >/dev/null
done
wipefs --all --force "$TARGET" >/dev/null
sgdisk --zap-all "$TARGET" >/dev/null

parted -s --align optimal "$TARGET" mklabel gpt
parted -s --align optimal "$TARGET" mkpart BOOT fat32 1MiB 513MiB
parted -s "$TARGET" set 1 esp on
parted -s --align optimal "$TARGET" mkpart dvilOS ext4 513MiB 100%

partprobe "$TARGET" || true
udevadm settle

EFI_PART=$(partition_path "$TARGET" 1)
ROOT_PART=$(partition_path "$TARGET" 2)
for _ in $(seq 1 20); do
  [[ -b $EFI_PART && -b $ROOT_PART ]] && break
  sleep 0.5
done
[[ -b $EFI_PART && -b $ROOT_PART ]] || die "No se han detectado las nuevas particiones."

mkfs.fat -F 32 -n BOOT "$EFI_PART"
create_root_filesystem
udevadm settle

# The desktop may automount newly created filesystems.
unmount_target
mkdir -p /mnt
mount "$ROOT_FS" /mnt
mkdir -p /mnt/boot
mount "$EFI_PART" /mnt/boot

printf '\nGenerando la configuración del equipo...\n'
nixos-generate-config --root /mnt
install -d -m 0755 -o root -g root /mnt/etc/dvilos
mv /mnt/etc/nixos/hardware-configuration.nix /mnt/etc/dvilos/hardware-configuration.nix
chown root:root /mnt/etc/dvilos/hardware-configuration.nix
if [[ $ENCRYPT -eq 1 ]]; then
  # nixos-generate-config normally detects LUKS; add the entry if it did not.
  if ! grep -Fq 'boot.initrd.luks.devices."cryptroot".device' /mnt/etc/dvilos/hardware-configuration.nix; then
    LUKS_UUID=$(cryptsetup luksUUID "$ROOT_PART")
    [[ -n $LUKS_UUID ]] || die "No se pudo obtener el UUID del volumen cifrado."
    LUKS_UUID="$LUKS_UUID" awk '
      /^}$/ { print "  boot.initrd.luks.devices.\"cryptroot\".device = \"/dev/disk/by-uuid/" ENVIRON["LUKS_UUID"] "\";"; }
      { print }
    ' /mnt/etc/dvilos/hardware-configuration.nix > /mnt/etc/dvilos/hardware-configuration.nix.tmp
    mv /mnt/etc/dvilos/hardware-configuration.nix.tmp /mnt/etc/dvilos/hardware-configuration.nix
    chown root:root /mnt/etc/dvilos/hardware-configuration.nix
    grep -Fq 'boot.initrd.luks.devices."cryptroot".device' /mnt/etc/dvilos/hardware-configuration.nix \
      || die "No se pudo configurar el desbloqueo del disco cifrado."
  fi
fi
chmod 644 /mnt/etc/dvilos/hardware-configuration.nix
rm -f /mnt/etc/nixos/configuration.nix
rmdir /mnt/etc/nixos

cat > /mnt/etc/dvilos/local.nix <<EOF
{
  hostname = $(nix_string "$HOST_NAME");
  username = $(nix_string "$USERNAME");
  fullName = $(nix_string "$FULL_NAME");
  authorizedKeys = [ ];
  timezone = $(nix_string "$TIMEZONE");
  locale = $(nix_string "$LOCALE");
  keymap = $(nix_string "$KEYMAP");
  # selectedApps lists the installed catalog apps and takes precedence.
  # Remove selectedApps to use includeApps: true for all apps, false for none.
  includeApps = $INCLUDE_APPS;
  selectedApps = $(selected_apps_nix);
  # Additional Nixpkgs packages, e.g. [ "gimp" "kdePackages.kdenlive" ].
  extraPackages = [ ];
}
EOF
chown root:root /mnt/etc/dvilos/local.nix
chmod 644 /mnt/etc/dvilos/local.nix

printf '\nDescargando dvilOS...\n'
git clone "$REPO_URL" /mnt/etc/nixos
git -C /mnt/etc/nixos fetch --tags origin

TARGET_TAG=""
if [[ -n $ISO_VERSION ]] && git -C /mnt/etc/nixos show-ref --verify --quiet "refs/tags/v$ISO_VERSION"; then
  TARGET_TAG="v$ISO_VERSION"
else
  TARGET_TAG=$(git -C /mnt/etc/nixos tag --list 'v[0-9]*' --sort=-v:refname | sed -n '1p')
fi

if [[ -n $TARGET_TAG ]]; then
  printf 'Usando la versión %s.\n' "$TARGET_TAG"
  git -C /mnt/etc/nixos checkout --detach "refs/tags/$TARGET_TAG"
else
  printf 'No hay etiquetas de versión; se usará la rama main.\n'
  git -C /mnt/etc/nixos checkout main
fi

# nixos-install evaluates the flake from the Live environment. Expose the
# target's machine-local configuration there only while installing.
if [[ ! -d /etc/dvilos ]]; then
  mkdir -p /etc/dvilos
  CREATED_LOCAL_DIR=1
fi
mount --bind /mnt/etc/dvilos /etc/dvilos
LOCAL_BOUND=1

printf '\nInstalando dvilOS (%s). Esto puede tardar un rato...\n' "$PROFILE_NAME"
nixos-install --no-root-passwd --impure --flake /mnt/etc/nixos#dvilOS

printf '%s:%s\n' "$USERNAME" "$PASSWORD" | nixos-enter --root /mnt -c chpasswd
PASSWORD=""
nixos-enter --root /mnt -c "chown -R $USERNAME:users /etc/nixos"

umount /etc/dvilos
LOCAL_BOUND=0
if [[ $CREATED_LOCAL_DIR -eq 1 ]]; then
  rmdir /etc/dvilos 2>/dev/null || true
  CREATED_LOCAL_DIR=0
fi

sync
umount -R /mnt || printf 'Aviso: no se pudo desmontar /mnt; se desmontará al reiniciar.\n' >&2
if [[ $CRYPT_OPENED -eq 1 ]]; then
  if ! close_cryptroot; then
    printf 'Aviso: no se pudo cerrar el volumen cifrado; se cerrará al reiniciar.\n' >&2
    CRYPT_OPENED=0
  fi
fi

printf '\n%s=== dvilOS se ha instalado correctamente ===%s\n' "$BOLD" "$RESET"
printf 'Tipo de instalación: %s\n' "$PROFILE_NAME"
printf 'Puedes cambiar las aplicaciones más adelante en /etc/dvilos/local.nix:\n'
printf '  selectedApps = [ ... ];  -> aplicaciones del catálogo que quieres instalar\n'
printf '  extraPackages = [ ... ]; -> paquetes adicionales de Nixpkgs\n'
printf 'Después aplica el cambio con: sudo nixos-rebuild switch --impure --flake /etc/nixos#dvilOS\n'
if [[ $ENCRYPT -eq 1 ]]; then
  printf 'El disco está cifrado: dvilOS te pedirá la contraseña de cifrado en cada arranque.\n'
fi
printf 'Retira el pendrive USB antes de volver a arrancar el equipo.\n\n'
ask answer "¿Quieres reiniciar ahora? (S/n)" "S"
case "$answer" in
  s|S|si|SI|Si|sí|Sí|y|Y|yes)
    reboot
    ;;
  *)
    printf 'Puedes reiniciar más tarde con el comando reboot.\n'
    ;;
esac
