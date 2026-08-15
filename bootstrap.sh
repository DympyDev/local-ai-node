#!/usr/bin/env bash
set -Eeuo pipefail

readonly EXIT_UNSUPPORTED_HOST=3
readonly SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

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
[[ -f "$SCRIPT_DIR/ansible/playbook.yml" ]] || \
  die "ansible/playbook.yml was not found; clone the repository before running bootstrap"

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

printf '\nSetup foundation complete. Run: ai-node doctor\n'
