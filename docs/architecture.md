# Architecture

Local AI Node separates the stable application API from GPU-specific execution
engines. Developer tools use Lemonade at `http://127.0.0.1:13305`; Lemonade
owns model processes and backend selection.

```text
Developer tools
      |
      | OpenAI-compatible API
      v
Lemonade Server (lemond)
      |
      +-- llama.cpp ROCm    preferred after a successful smoke test
      |
      +-- llama.cpp Vulkan  installed and tested fallback
```

## Configuration ownership

- `bootstrap.sh` validates the host, installs `ansible-core`, records logs, and
  runs the playbook.
- Ansible owns convergent host changes in small roles.
- `/etc/local-ai-node/config.json` records user selections.
- `/var/lib/local-ai-node/*.json` records observed and validated state.
- `/var/lib/local-ai-node/reboot-required.d/` records independent reasons a
  reboot is needed.
- `/var/log/local-ai-node/` contains setup logs without credentials.
- `/usr/local/bin/ai-node` provides read-only status and diagnostics.

## Role order

1. `preflight` requires Ubuntu 24.04 and UEFI.
2. `base` installs small host prerequisites and the CLI.
3. `amd_host` validates AMD DRM and Vulkan access.
4. `memory` applies the selected TTM profile through pinned `amd-ttm`.
5. `lemonade` installs and confines the local service to loopback.
6. `backends` installs and executes ROCm and Vulkan inference tests.
7. `boot` optionally integrates a conclusively separate Windows drive.
8. `doctor` reports final readiness as the invoking user.

## Safety boundaries

The project does not install an operating system, repartition disks, modify
BitLocker, alter firmware settings, replace the inbox `amdgpu` kernel driver,
disable Secure Boot/TPM, or expose Lemonade to the LAN. A project-owned GRUB
drop-in is the only bootloader change, and it is created only for a verified
two-drive layout.
