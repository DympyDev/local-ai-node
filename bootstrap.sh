#!/usr/bin/env bash
set -Eeuo pipefail

readonly EXIT_UNSUPPORTED_HOST=3
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
readonly SCRIPT_DIR
readonly -a ORIGINAL_ARGS=("$@")

profile="workstation"
memory_profile="balanced"
boot_mode="auto"
assume_yes=false
reboot_requested=false
verbose=false

usage() {
  cat <<'EOF'
Usage: ./bootstrap.sh [options]

Options:
  --profile workstation|appliance
  --memory balanced|large|maximum|system|<GiB>
  --boot auto|single|dual
  --yes       Accept the displayed plan without prompting
  --reboot    Reboot if a completed setup reports that it is required
  --verbose   Enable verbose Ansible output
  --help      Show this help
EOF
}

die() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 2
}

while (($#)); do
  case "$1" in
    --profile)
      (($# >= 2)) || die "--profile requires a value"
      profile="$2"
      shift 2
      ;;
    --memory)
      (($# >= 2)) || die "--memory requires a value"
      memory_profile="$2"
      shift 2
      ;;
    --boot)
      (($# >= 2)) || die "--boot requires a value"
      boot_mode="$2"
      shift 2
      ;;
    --yes)
      assume_yes=true
      shift
      ;;
    --reboot)
      reboot_requested=true
      shift
      ;;
    --verbose)
      verbose=true
      shift
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      die "unknown option: $1"
      ;;
  esac
done

[[ "$profile" == "workstation" || "$profile" == "appliance" ]] || \
  die "--profile must be workstation or appliance"
[[ "$boot_mode" == "auto" || "$boot_mode" == "single" || "$boot_mode" == "dual" ]] || \
  die "--boot must be auto, single, or dual"
if [[ ! "$memory_profile" =~ ^(balanced|large|maximum|system|[1-9][0-9]*)$ ]]; then
  die "--memory must be balanced, large, maximum, system, or a positive GiB value"
fi

if [[ ! -r /etc/os-release ]]; then
  printf 'ERROR: Unable to identify the operating system.\n' >&2
  exit "$EXIT_UNSUPPORTED_HOST"
fi

# shellcheck disable=SC1091
source /etc/os-release
if [[ "${ID:-}" != "ubuntu" || "${VERSION_ID:-}" != "24.04" ]]; then
  printf 'ERROR: Ubuntu 24.04 LTS is required for v0.1.\nDetected: %s\n' \
    "${PRETTY_NAME:-unknown}" >&2
  exit "$EXIT_UNSUPPORTED_HOST"
fi

[[ $EUID -ne 0 ]] || die "run bootstrap as a normal user; it will request sudo when needed"

if [[ ! -f "$SCRIPT_DIR/ansible/playbook.yml" ]]; then
  repository="${AI_NODE_REPOSITORY:-}"
  release_ref="${AI_NODE_VERSION:-v0.1.0}"
  [[ -n "$repository" ]] || die \
    "piped setup requires AI_NODE_REPOSITORY=https://github.com/<owner>/<repo>"
  repository="${repository%.git}"
  download_dir="$(mktemp -d)"
  archive="$download_dir/source.tar.gz"
  cleanup_download() {
    # shellcheck disable=SC2317  # Invoked indirectly by the EXIT trap.
    rm -rf -- "$download_dir"
  }
  trap cleanup_download EXIT
  printf 'Fetching Local AI Node %s from %s...\n' "$release_ref" "$repository"
  curl -fsSL "$repository/archive/refs/tags/$release_ref.tar.gz" -o "$archive"
  tar -xzf "$archive" -C "$download_dir"
  fetched_playbook="$(find "$download_dir" -mindepth 3 -maxdepth 3 -type f \
    -path '*/ansible/playbook.yml' -print -quit)"
  [[ -n "$fetched_playbook" ]] || die "downloaded release does not contain ansible/playbook.yml"
  fetched_root="$(dirname -- "$(dirname -- "$fetched_playbook")")"
  set +e
  bash "$fetched_root/bootstrap.sh" "${ORIGINAL_ARGS[@]}"
  remote_rc=$?
  set -e
  exit "$remote_rc"
fi

version="$(tr -d '[:space:]' < "$SCRIPT_DIR/VERSION")"
cpu="$(awk -F: '/^model name[[:space:]]*:/{sub(/^[[:space:]]+/, "", $2); print $2; exit}' /proc/cpuinfo)"
memory_gib="$(awk '/^MemTotal:/{printf "%.1f", $2 / 1024 / 1024}' /proc/meminfo)"

cat <<EOF
Local AI Node Setup v${version}

Detected
  OS       ${PRETTY_NAME}
  CPU      ${cpu:-unknown}
  RAM      ${memory_gib:-unknown} GiB

Selected
  Profile  ${profile}
  Memory   ${memory_profile}
  Boot     ${boot_mode}
EOF

if [[ "$assume_yes" != true ]]; then
  if [[ ! -t 0 ]]; then
    die "non-interactive input requires --yes"
  fi
  read -r -p "Proceed? [Y/n] " answer
  [[ "${answer:-y}" =~ ^[Yy]$ ]] || exit 0
fi

sudo -v

sudo install -d -o root -g root -m 0750 /var/log/local-ai-node
setup_log="/var/log/local-ai-node/setup-$(date -u +%Y%m%dT%H%M%SZ).log"
sudo install -o root -g root -m 0640 /dev/null "$setup_log"
exec > >(sudo tee -a "$setup_log") 2>&1
setup_exit_status=0
error_exit_status=0
trap 'setup_exit_status=$?; printf "Setup ended (exit %s) at %s\\n" "$setup_exit_status" "$(date -u +%FT%TZ)"' EXIT
trap 'error_exit_status=$?; printf "FAILED at line %s (exit %s): %s\\n" "$LINENO" "$error_exit_status" "$BASH_COMMAND" >&2' ERR

printf '\nSetup started at %s\n' "$(date -u +%FT%TZ)"
printf 'Log: %s\n' "$setup_log"
printf 'Version: v%s\nProfile: %s\nMemory: %s\nBoot: %s\n' \
  "$version" "$profile" "$memory_profile" "$boot_mode"
printf 'CPU: %s\nRAM: %s GiB\n' "${cpu:-unknown}" "${memory_gib:-unknown}"

if ! command -v ansible-playbook >/dev/null 2>&1; then
  printf 'Installing the minimal Ansible prerequisite...\n'
  sudo apt-get update
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends ansible-core
fi

ansible_args=(
  -i "$SCRIPT_DIR/ansible/inventory.local.yml"
  "$SCRIPT_DIR/ansible/playbook.yml"
  --extra-vars "ai_node_profile=$profile ai_node_memory_profile=$memory_profile ai_node_boot_mode=$boot_mode"
)
[[ "$verbose" == true ]] && ansible_args+=("-vv")

ANSIBLE_CONFIG="$SCRIPT_DIR/ansible/ansible.cfg" \
  ANSIBLE_NOCOWS=1 \
  ansible-playbook "${ansible_args[@]}"

if [[ "$reboot_requested" == true ]]; then
  if find /var/lib/local-ai-node/reboot-required.d -mindepth 1 -maxdepth 1 -type f -print -quit 2>/dev/null | grep -q .; then
    printf 'Setup requires a reboot. Rebooting now because --reboot was supplied.\n'
    sudo systemctl reboot
    exit 0
  fi
  printf 'No setup changes require a reboot; the system was not rebooted.\n'
elif find /var/lib/local-ai-node/reboot-required.d -mindepth 1 -maxdepth 1 -type f -print -quit 2>/dev/null | grep -q .; then
  printf '\nSetup completed, but a reboot is required.\n'
  printf 'Reboot, then run: ai-node doctor\n'
  exit 4
fi

printf '\nSetup complete. Run: ai-node doctor\n'
