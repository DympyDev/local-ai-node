#!/usr/bin/env bash
set -Eeuo pipefail

REPOSITORY_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
readonly REPOSITORY_ROOT
export PATH="$REPOSITORY_ROOT/tests/fixtures/bin:$PATH"

temporary_dir="$(mktemp -d)"
cleanup() {
  # shellcheck disable=SC2317  # Invoked indirectly by the EXIT trap.
  rm -rf -- "$temporary_dir"
}
trap cleanup EXIT

ready_report="$REPOSITORY_ROOT/tests/fixtures/doctor-ready.json"
saved_report="$temporary_dir/saved.json"
ready_output="$temporary_dir/ready.txt"
AI_NODE_TEST_REPORT="$ready_report" \
  "$REPOSITORY_ROOT/scripts/acceptance.sh" "$saved_report" >"$ready_output"
grep -q 'Acceptance passed: 14 checks.' "$ready_output"
cmp "$ready_report" "$saved_report"

vulkan_report="$temporary_dir/no-vulkan.json"
jq '.inference.vulkanBackendHealthy = false' "$ready_report" >"$vulkan_report"
if AI_NODE_TEST_REPORT="$vulkan_report" \
  "$REPOSITORY_ROOT/scripts/acceptance.sh" >"$temporary_dir/vulkan.txt" 2>&1; then
  printf 'acceptance unexpectedly passed without a Vulkan fallback\n' >&2
  exit 1
fi
grep -q 'FAIL  Vulkan inference fallback is healthy' "$temporary_dir/vulkan.txt"

degraded_report="$temporary_dir/vulkan-only.json"
jq '.inference.rocmBackendHealthy = false |
    .inference.defaultBackend = "llamacpp-vulkan" |
    .warnings = ["ROCm backend is unavailable or failed validation"]' \
  "$ready_report" >"$degraded_report"
AI_NODE_TEST_REPORT="$degraded_report" AI_NODE_TEST_STATUS=1 \
  "$REPOSITORY_ROOT/scripts/acceptance.sh" >"$temporary_dir/degraded.txt"
grep -q 'Acceptance passed: 14 checks.' "$temporary_dir/degraded.txt"
grep -q 'ROCm backend is unavailable' "$temporary_dir/degraded.txt"

stale_windows_report="$temporary_dir/stale-windows-entry.json"
jq '.boot.windowsEfiEntry = true |
    .boot.windowsDetected = false |
    .boot.mode = "single" |
    .warnings = ["stale Windows UEFI entry does not resolve to an installed disk"]' \
  "$ready_report" >"$stale_windows_report"
AI_NODE_TEST_REPORT="$stale_windows_report" AI_NODE_TEST_STATUS=1 \
  "$REPOSITORY_ROOT/scripts/acceptance.sh" >"$temporary_dir/stale-windows.txt"
grep -q 'Acceptance passed: 14 checks.' "$temporary_dir/stale-windows.txt"
grep -q 'stale Windows UEFI entry' "$temporary_dir/stale-windows.txt"

printf 'Acceptance harness integration tests passed.\n'
