# Framework acceptance run

Run this checklist on the Framework Desktop after Ubuntu 24.04.4 LTS Desktop
is installed. It separates machine-verifiable requirements from the safety
properties that are established by code review and before/after observation.

## First configuration

From the `feat/complete-v0.1` checkout:

```bash
./bootstrap.sh --profile workstation --memory balanced --boot auto --yes
```

The normal first result is exit code `4`, because a new TTM allocation requires
a reboot. Setup should still exercise the Vulkan fallback and attempt ROCm when
the runtime supports it before returning that code. Reboot and run the same
command again:

```bash
sudo reboot
./bootstrap.sh --profile workstation --memory balanced --boot auto --yes
```

The post-reboot run is also the idempotence check. Its Ansible recap should
contain `changed=0` unless an upstream apt package was updated between runs.
Every run has a timestamped log under `/var/log/local-ai-node/`.

## Automated acceptance

Run the read-only acceptance harness and save its JSON evidence outside the
repository:

```bash
./scripts/acceptance.sh "$HOME/ai-node-acceptance.json"
```

It checks the supported OS and firmware mode, AMD/Vulkan access, group
permissions, active TTM target, Lemonade service and loopback binding, real
Vulkan fallback health, ROCm preference, doctor state, and safe boot-layout
detection. ROCm may be unavailable as long as Vulkan succeeds; that produces a
usable warning rather than a failed installation.

## Acceptance evidence matrix

| Specification criterion | Evidence |
| --- | --- |
| Ubuntu 24.04.4 Desktop and UEFI | Bootstrap preflight plus acceptance JSON |
| AMD GPU, Vulkan, and device permissions | `amd` and `hardware` acceptance checks |
| Requested TTM profile | `memory` check after reboot; 128 GB balanced target is 96 GiB |
| Lemonade installed and localhost reachable | `inference` service/API checks |
| Accelerated backend and ROCm preference | Real setup smoke tests plus persisted doctor state |
| Vulkan fallback | Mandatory real Vulkan smoke test and acceptance check |
| Human and JSON doctor | Bootstrap final gate and saved acceptance report |
| Idempotent rerun | Post-reboot Ansible recap and second setup log |
| Ubuntu-only support | A no-Windows result must report boot mode `single` |
| Safe two-drive integration | Windows/Ubuntu disk ancestry, UEFI entries, and GRUB check |
| No Windows partition mutation | No project task mounts, formats, resizes, or writes a Windows partition; compare Windows disk state before/after if dual boot is used |
| Security features remain unchanged | Scripts only query Secure Boot/TPM/BitLocker; firmware and Windows preparation remain manual |
| No LAN API exposure | Listener and API URL checks require `127.0.0.1:13305` |

## What to retain for a failing run

Keep the following when reporting the first hardware incompatibility:

```bash
ai-node doctor --json
sudo ls -lt /var/log/local-ai-node
sudo journalctl -u lemond --no-pager -n 300
vulkaninfo --summary
```

Do not include BitLocker recovery keys, credentials, or tokens.
