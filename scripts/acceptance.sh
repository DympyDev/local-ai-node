#!/usr/bin/env bash
set -Eeuo pipefail

if [[ $EUID -eq 0 ]]; then
  printf 'ERROR: run acceptance checks as the normal desktop user, not root.\n' >&2
  exit 2
fi

for command in ai-node jq; do
  if ! command -v "$command" >/dev/null 2>&1; then
    printf 'ERROR: required command is unavailable: %s\n' "$command" >&2
    exit 2
  fi
done

report="$(mktemp)"
cleanup() {
  # shellcheck disable=SC2317  # Invoked indirectly by the EXIT trap.
  rm -f -- "$report"
}
trap cleanup EXIT

set +e
ai-node doctor --json >"$report"
doctor_status=$?
set -e

case "$doctor_status" in
  0|1)
    ;;
  4)
    printf 'ERROR: a reboot is still required; reboot and rerun the bootstrap.\n' >&2
    exit 4
    ;;
  *)
    printf 'ERROR: ai-node doctor failed with exit %s.\n' "$doctor_status" >&2
    jq -r '.failures[]? | "  - \(.)"' "$report" >&2
    exit "$doctor_status"
    ;;
esac

passes=0
failures=0

check() {
  local description="$1"
  local filter="$2"
  if jq -e "$filter" "$report" >/dev/null; then
    printf 'PASS  %s\n' "$description"
    passes=$((passes + 1))
  else
    printf 'FAIL  %s\n' "$description"
    failures=$((failures + 1))
  fi
}

check 'diagnostic schema and v0.1 version' \
  '.schemaVersion == 1 and (.version | test("^0\\.1\\."))'
check 'Ubuntu 24.04 and UEFI' \
  '.system.supported == true and .system.firmware == "UEFI"'
check 'AMD GPU and accessible render device' \
  '(.hardware.gpu | type) == "string" and (.amd.accessibleRenderDevices | length) > 0'
check 'render/video group membership' \
  '.amd.renderGroup == true and .amd.videoGroup == true'
check 'Vulkan exposes the AMD GPU' '.amd.vulkanHealthy == true'
check 'requested TTM profile is active' \
  '.memory.pendingReboot == false and
   (.memory.profile == "system" or
    ((.memory.targetGiB | type) == "number" and
     (.memory.activeGiB - .memory.targetGiB | fabs) <= 0.1))'
check '128 GB balanced profile targets 96 GiB' \
  'if .memory.profile == "balanced" and
      .hardware.memoryGiB >= 120 and .hardware.memoryGiB < 136
   then .memory.targetGiB == 96 else true end'
check 'Lemonade service and API are healthy' \
  '.inference.lemonadeInstalled == true and
   .inference.serviceRunning == true and .inference.apiHealthy == true'
check 'Lemonade is localhost-only' \
  '.inference.apiUrl == "http://127.0.0.1:13305" and
   .inference.localhostOnly == true'
check 'Vulkan inference fallback is healthy' \
  '.inference.vulkanBackendHealthy == true'
check 'at least one accelerated backend is healthy' \
  '.inference.rocmBackendHealthy == true or
   .inference.vulkanBackendHealthy == true'
check 'healthy ROCm is preferred, otherwise Vulkan is selected' \
  'if .inference.rocmBackendHealthy
   then .inference.defaultBackend == "llamacpp-rocm"
   else .inference.defaultBackend == "llamacpp-vulkan" end'
check 'boot layout is safe for the detected installation' \
  'if .boot.windowsDetected
   then .boot.separatePhysicalDisks == true and
        .boot.windowsEfiEntry == true and .boot.ubuntuEfiEntry == true and
        .boot.integrationConfigured == true
   else .boot.mode == "single" end'
check 'doctor reports no required failures' '(.failures | length) == 0'

if [[ -n "${1:-}" ]]; then
  install -m 0644 "$report" "$1"
  printf '\nSaved diagnostic evidence to %s\n' "$1"
fi

if ((failures > 0)); then
  printf '\nAcceptance failed: %s passed, %s failed.\n' "$passes" "$failures" >&2
  exit 1
fi

printf '\nAcceptance passed: %s checks.\n' "$passes"
if ((doctor_status == 1)); then
  printf 'The workstation is usable with these non-blocking warnings:\n'
  jq -r '.warnings[]? | "  - \(.)"' "$report"
fi
