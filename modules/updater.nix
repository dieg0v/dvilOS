{ lib, pkgs, ... }:

let
  dvilosVersion = lib.strings.trim (builtins.readFile ../VERSION);

  dvilosUpdate = pkgs.writeShellApplication {
    name = "dvilos-update";
    checkPhase = "";
    runtimeInputs = with pkgs; [
      coreutils
      curl
      git
      gnugrep
      gnused
      jq
    ];
    text = ''
      set -euo pipefail

      REPO_URL="https://github.com/dieg0v/dvilOS.git"
      API_BASE="https://api.github.com/repos/dieg0v/dvilOS"
      FLAKE_DIR="/etc/nixos"
      VERSION_FILE="/etc/dvilos-version"
      CACHE_DIR="''${XDG_CACHE_HOME:-$HOME/.cache}/dvilos-update"
      STATUS_FILE="$CACHE_DIR/status.json"

      MODE="update"
      HUMAN=0
      INTERACTIVE=0
      USE_MAIN=0
      TARGET_TAG=""

      usage() {
        cat <<'USAGE'
Uso: dvilos-update [opciones]

Opciones:
  --check          Comprueba si hay una nueva Release en GitHub y guarda status.json
  --human          Muestra el resultado de --check en formato legible
  --interactive    Pausa al finalizar (ideal para ejecutar en Ghostty)
  --main           Actualiza desde la rama main en lugar de la última Release
  --tag <tag>      Actualiza a una etiqueta/Release concreta (p. ej. v0.2.0)
  -h, --help       Muestra esta ayuda
USAGE
      }

      while [ $# -gt 0 ]; do
        case "$1" in
          --check)
            MODE="check"
            ;;
          --human)
            HUMAN=1
            MODE="check"
            ;;
          --interactive)
            INTERACTIVE=1
            ;;
          --main)
            USE_MAIN=1
            ;;
          --tag)
            shift
            if [ $# -eq 0 ]; then
              echo "Error: --tag requiere un argumento." >&2
              exit 1
            fi
            TARGET_TAG="$1"
            ;;
          -h|--help)
            usage
            exit 0
            ;;
          *)
            echo "Opción desconocida: $1" >&2
            usage >&2
            exit 1
            ;;
        esac
        shift
      done

      pause_if_interactive() {
        if [ "$INTERACTIVE" -eq 1 ]; then
          echo ""
          read -r -p "Pulsa Enter para cerrar..." _ || true
        fi
      }

      read_current_version() {
        if [ -r "$VERSION_FILE" ]; then
          tr -d '[:space:]' < "$VERSION_FILE"
        elif [ -r "$FLAKE_DIR/VERSION" ]; then
          tr -d '[:space:]' < "$FLAKE_DIR/VERSION"
        else
          echo "0.0.0"
        fi
      }

      is_newer_version() {
        local current="$1"
        local candidate="$2"
        if [ -z "$candidate" ] || [ "$candidate" = "$current" ]; then
          return 1
        fi
        local highest
        highest=$(printf '%s\n%s\n' "$current" "$candidate" | sort -V | tail -n1)
        [ "$highest" = "$candidate" ]
      }

      check_updates() {
        local current checked_at tmp_body http_code
        local latest latest_tag release_name release_notes release_url published_at
        local update_available status_kind

        current=$(read_current_version)
        checked_at=$(date '+%d/%m/%Y %H:%M')
        latest="$current"
        latest_tag=""
        release_name=""
        release_notes=""
        release_url="https://github.com/dieg0v/dvilOS/releases"
        published_at=""
        update_available="false"
        status_kind="up_to_date"

        mkdir -p "$CACHE_DIR"
        tmp_body=$(mktemp)
        trap 'rm -f "$tmp_body"' RETURN

        http_code=$(curl -sS -L --max-time 15 \
          -H "Accept: application/vnd.github+json" \
          -H "User-Agent: dvilos-update" \
          -w '%{http_code}' \
          -o "$tmp_body" \
          "$API_BASE/releases/latest" || echo "000")

        if [ "$http_code" = "200" ]; then
          latest_tag=$(jq -r '.tag_name // ""' "$tmp_body")
          latest="''${latest_tag#v}"
          release_name=$(jq -r '.name // .tag_name // ""' "$tmp_body")
          release_notes=$(jq -r '.body // ""' "$tmp_body")
          release_url=$(jq -r '.html_url // "https://github.com/dieg0v/dvilOS/releases"' "$tmp_body")
          published_at=$(jq -r '.published_at // ""' "$tmp_body")

          if [ -n "$latest" ] && is_newer_version "$current" "$latest"; then
            update_available="true"
            status_kind="update_available"
          else
            status_kind="up_to_date"
          fi
        elif [ "$http_code" = "404" ]; then
          http_code=$(curl -sS -L --max-time 15 \
            -H "Accept: application/vnd.github+json" \
            -H "User-Agent: dvilos-update" \
            -w '%{http_code}' \
            -o "$tmp_body" \
            "$API_BASE/tags?per_page=1" || echo "000")

          if [ "$http_code" = "200" ] && [ "$(jq 'length' "$tmp_body")" -gt 0 ]; then
            latest_tag=$(jq -r '.[0].name // ""' "$tmp_body")
            latest="''${latest_tag#v}"
            release_name="$latest_tag"
            release_url="https://github.com/dieg0v/dvilOS/tags"
            if [ -n "$latest" ] && is_newer_version "$current" "$latest"; then
              update_available="true"
              status_kind="update_available"
            else
              status_kind="up_to_date"
            fi
          else
            status_kind="no_releases"
          fi
        else
          status_kind="error"
        fi

        local json tmp_status
        json=$(jq -n \
          --arg current "$current" \
          --arg latest "$latest" \
          --arg latest_tag "$latest_tag" \
          --argjson update_available "$update_available" \
          --arg status "$status_kind" \
          --arg release_name "$release_name" \
          --arg release_notes "$release_notes" \
          --arg release_url "$release_url" \
          --arg published_at "$published_at" \
          --arg checked_at "$checked_at" \
          '{
            current: $current,
            latest: $latest,
            latest_tag: $latest_tag,
            update_available: $update_available,
            status: $status,
            release_name: $release_name,
            release_notes: $release_notes,
            release_url: $release_url,
            published_at: $published_at,
            checked_at: $checked_at
          }')

        tmp_status=$(mktemp "$CACHE_DIR/status.XXXXXX")
        printf '%s\n' "$json" > "$tmp_status"
        mv "$tmp_status" "$STATUS_FILE"

        if [ "$HUMAN" -eq 1 ]; then
          echo "dvilOS instalado: $current"
          case "$status_kind" in
            update_available)
              echo "Nueva versión disponible: $latest ($latest_tag)"
              echo "Enlace: $release_url"
              ;;
            no_releases)
              echo "Estado: aún no hay Releases publicadas en GitHub."
              ;;
            error)
              echo "Estado: no se pudo consultar GitHub (código HTTP $http_code)."
              ;;
            *)
              echo "Estado: sistema actualizado ($latest)."
              ;;
          esac
          echo "Última comprobación: $checked_at"
        else
          printf '%s\n' "$json"
        fi
      }

      if [ "$MODE" = "check" ]; then
        check_updates
        exit 0
      fi

      trap pause_if_interactive EXIT

      echo "=============================================="
      echo "  Actualizador de dvilOS"
      echo "=============================================="
      echo ""

      CURRENT_VERSION=$(read_current_version)
      echo "Versión instalada: dvilOS $CURRENT_VERSION"

      if [ ! -d "$FLAKE_DIR/.git" ]; then
        echo "Error: $FLAKE_DIR no es un repositorio Git." >&2
        exit 1
      fi

      if [ -n "$(git -C "$FLAKE_DIR" -c safe.directory="$FLAKE_DIR" status --porcelain)" ]; then
        echo "Aviso: hay cambios locales sin confirmar en $FLAKE_DIR." >&2
        echo "Guárdalos o haz commit antes de actualizar para no perder tu trabajo." >&2
        exit 1
      fi

      if [ "$USE_MAIN" -eq 1 ]; then
        echo "Descargando la última versión de la rama main desde GitHub (HTTPS)..."
        git -C "$FLAKE_DIR" -c safe.directory="$FLAKE_DIR" fetch "$REPO_URL" main
        git -C "$FLAKE_DIR" -c safe.directory="$FLAKE_DIR" checkout main
        git -C "$FLAKE_DIR" -c safe.directory="$FLAKE_DIR" merge --ff-only FETCH_HEAD
      else
        if [ -z "$TARGET_TAG" ]; then
          echo "Consultando la última Release en GitHub..."
          STATUS_JSON=$(check_updates)
          STATUS_KIND=$(printf '%s' "$STATUS_JSON" | jq -r '.status')
          TARGET_TAG=$(printf '%s' "$STATUS_JSON" | jq -r '.latest_tag')
          LATEST_VERSION=$(printf '%s' "$STATUS_JSON" | jq -r '.latest')

          if [ "$STATUS_KIND" = "no_releases" ] || [ -z "$TARGET_TAG" ]; then
            echo ""
            echo "Aún no hay ninguna Release publicada en github.com/dieg0v/dvilOS."
            echo "Si quieres actualizar desde la rama main en desarrollo, ejecuta:"
            echo "  dvilos-update --main"
            exit 0
          fi

          if [ "$STATUS_KIND" = "error" ]; then
            echo "Error: no se pudo consultar GitHub Releases. Revisa tu conexión a internet." >&2
            exit 1
          fi

          echo "Última Release encontrada: $TARGET_TAG (versión $LATEST_VERSION)"
        fi

        echo "Descargando etiqueta $TARGET_TAG desde GitHub (HTTPS)..."
        git -C "$FLAKE_DIR" -c safe.directory="$FLAKE_DIR" fetch --force "$REPO_URL" "refs/tags/$TARGET_TAG:refs/tags/$TARGET_TAG"
        git -C "$FLAKE_DIR" -c safe.directory="$FLAKE_DIR" checkout --detach "refs/tags/$TARGET_TAG"
      fi

      echo ""
      echo "Aplicando nueva generación de dvilOS (tus datos y contraseñas no se tocan)..."
      sudo nixos-rebuild switch --impure --flake "$FLAKE_DIR#dvilOS"

      NEW_VERSION=$(read_current_version)
      check_updates >/dev/null || true

      echo ""
      echo "=============================================="
      echo "  dvilOS actualizado a la versión $NEW_VERSION"
      echo "=============================================="

      REBOOT_NEEDED=0
      for item in kernel kernel-modules; do
        if [ -e "/run/booted-system/$item" ] && [ -e "/run/current-system/$item" ]; then
          if [ "$(readlink -f "/run/booted-system/$item")" != "$(readlink -f "/run/current-system/$item")" ]; then
            REBOOT_NEEDED=1
          fi
        fi
      done

      if [ "$REBOOT_NEEDED" -eq 1 ]; then
        echo ""
        echo "AVISO: Se ha actualizado el kernel o los módulos del sistema."
        echo "Se recomienda reiniciar el equipo para activar el nuevo kernel."
      else
        echo ""
        echo "Todos los cambios ya están activos (no es necesario reiniciar)."
      fi
    '';
  };

  dvilosUpdaterPlasmoid = pkgs.runCommand "dvilos-updater-plasmoid" { } ''
    mkdir -p $out/share/plasma/plasmoids/org.dvilos.updater/contents/ui
    sed "s|@DVILOS_VERSION@|${dvilosVersion}|g" \
      ${../files/dvilos-updater/metadata.json} \
      > $out/share/plasma/plasmoids/org.dvilos.updater/metadata.json
    sed "s|@DVILOS_VERSION@|${dvilosVersion}|g" \
      ${../files/dvilos-updater/contents/ui/main.qml} \
      > $out/share/plasma/plasmoids/org.dvilos.updater/contents/ui/main.qml
    cp ${../files/dvilos-updater/contents/ui/system-update-symbolic.svg} $out/share/plasma/plasmoids/org.dvilos.updater/contents/ui/system-update-symbolic.svg
  '';
in
{
  environment.systemPackages = [
    dvilosUpdate
    dvilosUpdaterPlasmoid
    pkgs.kdePackages.plasma5support
  ];

  systemd.user.services.dvilos-update-check = {
    description = "Check for dvilOS GitHub Releases updates";
    after = [ "network-online.target" ];
    serviceConfig = {
      Type = "oneshot";
      ExecStart = "${dvilosUpdate}/bin/dvilos-update --check";
    };
  };

  systemd.user.timers.dvilos-update-check = {
    description = "Periodically check for dvilOS updates";
    wantedBy = [ "timers.target" ];
    timerConfig = {
      OnStartupSec = "2min";
      OnUnitActiveSec = "6h";
      Persistent = true;
    };
  };
}
