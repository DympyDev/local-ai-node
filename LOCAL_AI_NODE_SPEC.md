# Local AI Node — v0.1 Implementation Specification

**Status:** Initial implementation specification  
**Target date:** 2026-08-15  
**Primary use case:** Reproducible local-AI development workstations based on AMD Ryzen AI / Strix Halo-class hardware  
**Reference machine:** Framework Desktop, AMD Ryzen AI Max+ 395, 128 GB unified memory

---

## 1. Objective

Build a small, versioned, reproducible setup project that turns a freshly installed Ubuntu machine into a ready-to-use local AI development workstation.

The intended user experience is:

```bash
curl -fsSL https://raw.githubusercontent.com/<owner>/<repo>/<tag>/bootstrap.sh | bash
```

or, after cloning the repository:

```bash
./bootstrap.sh
```

After one setup run and any required reboot, the machine should provide:

- a normal desktop environment suitable for less technical users;
- working AMD GPU access;
- a configurable unified-memory / TTM allocation suitable for local LLM workloads;
- Lemonade Server as the primary local inference service;
- ROCm-backed llama.cpp as the preferred backend when supported;
- Vulkan-backed llama.cpp as a fallback;
- a stable local API for development tooling;
- optional dual-boot integration when Windows and Ubuntu are installed on separate physical drives;
- a diagnostic command that reports whether the machine is ready.

The project should favor **repeatability, idempotency, recoverability, and conservative system changes** over squeezing out the final few percent of performance.

---

## 2. Design Principles

### 2.1 Treat the machine as an AI workstation, not only an inference appliance

The system must leave enough memory and CPU capacity for normal development work such as:

- VS Code or similar IDEs;
- browsers;
- Git;
- Node.js tooling;
- containers;
- agent harnesses;
- local services;
- terminal sessions.

Do not configure the maximum possible GPU/shared-memory allocation by default.

### 2.2 Prefer boring, documented host infrastructure

Use a conventional Linux installation and AMD-supported software paths where possible.

The v0.1 reference OS is:

> **Ubuntu 24.04.4 LTS Desktop**

Ubuntu 26.04 may be added later as a tested target after the project is stable.

Bazzite, Fedora, Arch, and other distributions are explicitly **not v0.1 targets**, even if much of the tooling happens to work on them.

### 2.3 Separate the inference API from the underlying backend

Applications should talk to Lemonade Server, not directly to ROCm, Vulkan, llama.cpp, or other execution engines.

Conceptually:

```text
Developer tooling
      │
      │ OpenAI / Ollama / Anthropic-compatible APIs
      ▼
┌──────────────────┐
│ Lemonade Server  │
└────────┬─────────┘
         │
   ┌─────┴─────────────┐
   │                   │
llama.cpp ROCm    llama.cpp Vulkan
 preferred          fallback
```

This allows the backend strategy to change without requiring changes to client applications.

### 2.4 Avoid destructive disk automation

The bootstrap must **never**:

- resize Windows partitions;
- repartition an existing Windows disk;
- create a single-drive dual-boot arrangement;
- erase disks;
- alter BitLocker settings;
- disable TPM;
- disable Secure Boot.

OS installation and destructive disk layout are outside the v0.1 bootstrap.

### 2.5 Everything should be safe to run again

The setup must be idempotent.

Running:

```bash
./bootstrap.sh
```

a second or tenth time should converge the machine on the requested state rather than duplicate configuration or introduce additional kernel arguments.

---

## 3. Supported System Layouts

v0.1 supports exactly two primary installation layouts.

### 3.1 Ubuntu-only

```text
Machine
└── NVMe
    └── Ubuntu 24.04.4 LTS Desktop
```

This is a fully supported configuration.

### 3.2 Dual boot using two physical drives

```text
Machine
│
├── NVMe 0
│   └── Windows 11
│       ├── Windows EFI System Partition
│       ├── Windows NTFS partition(s)
│       └── Windows Recovery
│
└── NVMe 1
    └── Ubuntu 24.04.4 LTS Desktop
        ├── Ubuntu EFI System Partition
        └── Linux filesystem(s)
```

Requirements:

- UEFI firmware;
- GPT partitioning;
- Windows and Ubuntu installed on separate physical drives;
- each OS should preferably have its own EFI System Partition;
- Secure Boot may remain enabled;
- TPM may remain enabled;
- BitLocker may remain enabled on the Windows disk.

The project may configure convenient boot integration after installation, but it must not create the partition layout itself.

### 3.3 Explicitly unsupported in v0.1

Do not implement automatic support for:

- Windows + Ubuntu on a single physical disk;
- Windows partition shrinking;
- automated BitLocker suspension;
- automated Windows installation;
- automated Ubuntu installation;
- custom ISO generation;
- PXE provisioning;
- disk cloning.

These may be future work.

---

## 4. Recommended Installation Order for Dual Boot

For a two-drive dual-boot machine:

1. Configure firmware for UEFI boot.
2. Keep Secure Boot enabled.
3. Keep TPM enabled.
4. Install Windows 11 to the first physical NVMe.
5. Allow Windows Setup to own that entire disk.
6. If BitLocker is enabled, ensure the recovery key is backed up somewhere outside the machine.
7. Install Ubuntu 24.04.4 LTS Desktop to the second physical NVMe.
8. Allow Ubuntu to own the second disk.
9. Boot Ubuntu.
10. Run this project's bootstrap.

The bootstrap should detect Windows automatically and configure boot convenience without modifying Windows partitions.

---

## 5. Reference Hardware

Initial development should target:

```text
Framework Desktop
AMD Ryzen AI Max+ 395
Radeon 8060S / gfx1151
128 GB unified memory
2 × M.2 NVMe slots
```

However, hardware detection must be capability-based rather than tied to this exact model.

The project should eventually work on other systems with:

- supported AMD Ryzen AI / Ryzen AI Max processors;
- at least 64 GB system/unified memory;
- an AMD GPU supported by the installed ROCm or Vulkan stack.

Do not use logic such as:

```bash
if [ "$CPU" = "AMD Ryzen AI Max+ 395" ]; then
    ...
fi
```

Prefer checking:

- CPU vendor and model for reporting;
- available system RAM;
- AMD DRM devices;
- `/dev/kfd`;
- `/dev/dri/render*`;
- Vulkan device availability;
- detected GPU architecture;
- Lemonade backend compatibility.

---

## 6. Host OS Baseline

The v0.1 supported host is:

```text
Ubuntu 24.04.4 LTS Desktop
```

Use the normal Ubuntu desktop installer and the inbox AMD kernel driver.

Avoid replacing the kernel-space `amdgpu` driver unless there is a documented and unavoidable requirement.

The bootstrap should reject or strongly warn on unsupported distributions.

Example:

```text
Detected OS: Fedora 43

This release currently supports Ubuntu 24.04 LTS only.

Continue in unsupported mode? [y/N]
```

For v0.1, unsupported mode may simply terminate instead of attempting installation.

---

## 7. Firmware Expectations

The diagnostic command should report the following when detectable:

```text
Firmware mode     UEFI
Secure Boot       enabled
TPM               available
```

Recommended state:

- UEFI: **enabled**
- CSM / Legacy Boot: **disabled**
- Secure Boot: **enabled**
- TPM: **enabled**
- dedicated / UMA frame buffer: **minimum practical value, normally 512 MB**

Linux should use dynamically available system memory through the AMD TTM mechanism instead of permanently reserving a very large UMA framebuffer in firmware.

The setup must not silently alter firmware settings.

---

## 8. Unified Memory / TTM Strategy

### 8.1 Default profile

Use a **balanced** memory profile corresponding to roughly 75% of installed RAM.

Examples:

| Installed RAM | Balanced TTM target |
|---:|---:|
| 64 GB | 48 GB |
| 96 GB | 72 GB |
| 128 GB | 96 GB |
| 192 GB | 144 GB |

This is the default because the machine is expected to run both inference and normal development workloads.

### 8.2 Profiles

Expose at least:

```text
balanced    75% of installed RAM
large       90% of installed RAM
maximum     installed RAM minus a conservative OS reserve
system      do not modify TTM configuration
custom      explicit GiB amount
```

Suggested maximum-profile reserve:

```text
max(8 GiB, 10% of total RAM)
```

Do not assume that all theoretically allocatable memory should be given to GPU workloads.

### 8.3 Configuration mechanism

Prefer AMD's current `amd-ttm` helper from `amd-debug-tools` where available.

Conceptual flow:

```bash
sudo apt install -y pipx
pipx ensurepath
pipx install amd-debug-tools

amd-ttm
amd-ttm --set 96
```

The implementation must verify the exact currently installed CLI behavior instead of blindly assuming the command syntax.

If `amd-ttm` is unavailable or incompatible, fail with a useful diagnostic rather than silently applying legacy kernel parameters.

Legacy direct manipulation of `ttm.pages_limit` should not be the normal v0.1 path.

### 8.4 Reboot handling

If changing the TTM allocation requires a reboot:

- clearly report that;
- finish all safe installation steps first;
- exit with a distinct status/message indicating a reboot is required;
- do not automatically reboot unless the user passed an explicit flag such as:

```bash
--reboot
```

---

## 9. Primary Inference Layer: Lemonade Server

Lemonade Server is the primary local-AI service.

Reasons:

- suitable for AMD Ryzen AI systems;
- manages multiple execution backends;
- provides a web UI / user-facing interface;
- exposes local APIs suitable for application development;
- reduces coupling between applications and inference engines.

The desired stable endpoint is:

```text
http://127.0.0.1:13305
```

Applications should be able to target Lemonade using supported compatibility APIs instead of binding to a specific llama.cpp process.

### 9.1 Default network policy

The service must bind to localhost by default.

Do **not** expose Lemonade on:

```text
0.0.0.0
```

without explicit user action and authentication/firewall configuration.

Remote serving is future/optional functionality.

---

## 10. Inference Backend Policy

### 10.1 Preferred backend

Install and validate:

```text
llama.cpp + ROCm
```

when supported by the hardware/runtime.

### 10.2 Fallback backend

Also install and validate:

```text
llama.cpp + Vulkan
```

This fallback should be available even when ROCm is working, because it is useful for:

- compatibility testing;
- performance comparisons;
- handling model/runtime regressions.

### 10.3 Backend selection

Preferred behavior:

```text
ROCm backend healthy?
    yes → use ROCm as default
    no  → try Vulkan

Vulkan healthy?
    yes → use Vulkan as default
    no  → report AI runtime failure
```

Do not claim a machine is ready merely because packages installed successfully.

Actually perform a small inference/backend health test.

### 10.4 Full ROCm SDK

Do not install the entire ROCm developer SDK in the normal workstation profile unless it is required for the selected Lemonade backend.

Provide a future or optional `developer` profile that may include:

- full system ROCm;
- HIP compiler tooling;
- PyTorch ROCm;
- vLLM;
- AI/ML development packages.

The normal v0.1 workstation profile should remain smaller.

---

## 11. Optional GUI Tools

Lemonade's own desktop/web interface is sufficient for the v0.1 baseline.

Do not automatically install:

- LM Studio;
- Ollama;
- Open WebUI;
- Docker-based model UIs.

These may become opt-in features later.

Example future commands:

```bash
ai-node feature enable lm-studio
ai-node feature enable ollama
ai-node feature enable open-webui
```

The core system must not depend on any of them.

---

## 12. Bootstrap Architecture

Do not implement the entire project as one large Bash script.

Use a thin shell bootstrap and a configuration-management layer.

Recommended:

```text
bootstrap.sh
    │
    ├── validate host
    ├── install minimal prerequisites
    ├── fetch/pin project version
    └── run local Ansible playbook
```

Ansible should own the convergent system configuration.

### 12.1 Proposed repository structure

```text
local-ai-node/
├── README.md
├── LICENSE
├── bootstrap.sh
├── VERSION
│
├── ansible/
│   ├── playbook.yml
│   ├── inventory.local.yml
│   │
│   ├── group_vars/
│   │   └── all.yml
│   │
│   └── roles/
│       ├── preflight/
│       ├── base/
│       ├── amd_host/
│       ├── memory/
│       ├── lemonade/
│       ├── boot/
│       └── doctor/
│
├── bin/
│   └── ai-node
│
├── windows/
│   ├── README.md
│   ├── prepare-dualboot.ps1
│   └── doctor.ps1
│
├── tests/
│   ├── unit/
│   └── fixtures/
│
└── docs/
    ├── install-ubuntu.md
    ├── install-dualboot.md
    ├── troubleshooting.md
    └── architecture.md
```

The exact structure may evolve, but responsibilities should remain separated.

---

## 13. Bootstrap UX

Interactive usage:

```bash
./bootstrap.sh
```

Example UI:

```text
Local AI Node Setup

Detected
--------
OS              Ubuntu 24.04.4 LTS
CPU             AMD Ryzen AI Max+ 395
RAM             128 GB
AMD GPU         Radeon 8060S
Windows         detected on separate NVMe

Profile
-------
1. Workstation        [recommended]
2. AI Appliance
3. AI Developer

GPU memory
----------
1. Balanced / 75%     [recommended]
2. Large / 90%
3. Maximum
4. System default
5. Custom

Boot
----
Dual-boot detected:
  Ubuntu
  Windows Boot Manager

Configure convenient dual-boot menu? [Y/n]

Proceed? [Y/n]
```

Non-interactive usage:

```bash
./bootstrap.sh \
  --profile workstation \
  --memory balanced \
  --boot auto
```

Possible flags:

```text
--profile workstation|appliance|developer
--memory balanced|large|maximum|system|<GiB>
--boot auto|single|dual
--reboot
--yes
--verbose
```

Only implement flags that are actually needed for v0.1. Do not overengineer the CLI.

---

## 14. Profiles

### 14.1 `workstation` — default

Target user: developer or technical hobbyist using the machine normally.

Install/configure:

- base system dependencies;
- Git;
- curl/wget and common CLI utilities;
- AMD validation tooling;
- balanced TTM allocation;
- Lemonade;
- ROCm inference backend;
- Vulkan fallback backend;
- dual-boot integration when detected;
- `ai-node` CLI.

Do not install a complete general-purpose developer environment unless required.

### 14.2 `appliance` — optional / minimal

Target user: primarily serving local models.

Potential differences:

- fewer development packages;
- may use a larger memory profile;
- may enable service auto-start more aggressively.

This can remain an alias/minor variation in early v0.1 if necessary.

### 14.3 `developer` — future or optional

Potential additions:

- full ROCm SDK;
- HIP tooling;
- PyTorch ROCm;
- vLLM;
- Node.js development environment;
- additional benchmarking tools.

Do not allow this profile to delay the core workstation implementation.

---

## 15. Dual-Boot Integration

### 15.1 Detection

When running on Ubuntu, detect:

- whether the machine booted in UEFI mode;
- available EFI boot entries;
- Windows Boot Manager;
- physical disks backing Windows and Ubuntu;
- whether Windows and Ubuntu are on separate physical drives.

Tools may include:

```bash
efibootmgr
lsblk
findmnt
blkid
```

Do not infer a safe two-drive arrangement solely from partition labels.

### 15.2 Supported dual-boot condition

Only enable automated integration when Windows and the running Ubuntu installation are conclusively on different physical disks.

If uncertain:

```text
Windows installation detected, but disk isolation could not be verified.

Automatic dual-boot configuration has been skipped.
```

### 15.3 Boot manager

Ubuntu may remain the default UEFI entry and provide a menu entry for Windows.

GRUB-based integration is acceptable for v0.1.

If Windows detection through GRUB requires `os-prober`, configure it explicitly and idempotently.

The project must preserve the ability to boot Windows directly through its native UEFI entry.

### 15.4 Future one-shot boot support

Design the `ai-node` CLI so this can be added later:

```bash
ai-node boot next windows
ai-node boot next ubuntu
```

This would ideally use UEFI `BootNext`, allowing one reboot into the other OS without changing the permanent default.

This feature is desirable but not required for initial v0.1 completion.

### 15.5 Windows preparation script

Provide an optional PowerShell helper for non-destructive interoperability checks.

It may:

- verify UEFI;
- report Secure Boot;
- report BitLocker state;
- report Fast Startup / hibernation state;
- optionally configure Windows to store the hardware clock in UTC;
- print the detected Windows disk;
- remind the user to back up BitLocker recovery information.

It must not:

- disable BitLocker automatically;
- disable Secure Boot;
- repartition disks;
- change the Windows boot partition destructively.

---

## 16. Windows Fast Startup / NTFS Policy

Do not disable Windows Fast Startup unconditionally.

If Ubuntu does not mount or write to Windows NTFS filesystems, simply report the state.

If the project later supports a shared NTFS data partition, warn when Windows Fast Startup/hibernation could leave that volume unsafe to mount read-write from Linux.

Example diagnostic:

```text
Windows Fast Startup     enabled
Shared Windows NTFS      not configured
                         OK
```

or:

```text
Windows Fast Startup     enabled
Shared Windows NTFS      detected

WARNING: Windows may leave this filesystem hibernated.
Disable Fast Startup before using it read-write from Linux.
```

---

## 17. `ai-node` CLI

Install a small system helper such as:

```bash
ai-node
```

Initial commands:

```bash
ai-node status
ai-node doctor
ai-node doctor --json
ai-node memory status
ai-node boot status
```

Optional early convenience:

```bash
ai-node memory balanced
ai-node memory large
ai-node memory maximum
```

Any operation that changes kernel/TTM state should clearly report when a reboot is required.

Avoid making `ai-node` a giant management platform. It is primarily a diagnostic/configuration helper.

---

## 18. `ai-node doctor`

This is a core v0.1 feature.

Example:

```text
Local AI Node
─────────────────────────────────────────────
System
  OS                  Ubuntu 24.04.4 LTS
  Kernel              6.x.x
  Firmware            UEFI
  Secure Boot         enabled

Hardware
  CPU                 AMD Ryzen AI Max+ 395
  RAM                 125.5 GiB
  GPU                 AMD Radeon 8060S
  GPU architecture    gfx1151

AMD
  /dev/kfd            OK
  render device       OK
  video group         OK
  render group        OK
  Vulkan              OK
  ROCm                OK

Memory
  Profile             balanced
  TTM target          96 GiB
  Pending reboot      no

Inference
  Lemonade            installed
  Service             running
  API                 http://127.0.0.1:13305
  API health          OK
  llama.cpp ROCm      OK
  llama.cpp Vulkan    OK
  Default backend     ROCm

Boot
  Configuration       dual-drive dual boot
  Ubuntu disk         /dev/nvme1n1
  Windows disk        /dev/nvme0n1
  Windows UEFI entry  OK
  Ubuntu UEFI entry   OK

Overall
  READY
```

### 18.1 Exit codes

Use meaningful exit codes.

Example:

```text
0  ready
1  warnings present, system usable
2  required component failed
3  unsupported host
4  reboot required
```

Exact codes may change, but machine-readable behavior is required.

### 18.2 JSON output

`ai-node doctor --json` should provide stable structured data suitable for future consumption by a web dashboard.

Example shape:

```json
{
  "ready": true,
  "system": {
    "os": "Ubuntu 24.04.4 LTS",
    "secureBoot": true
  },
  "hardware": {
    "cpu": "AMD Ryzen AI Max+ 395",
    "memoryGiB": 125.5,
    "gpu": "AMD Radeon 8060S",
    "architecture": "gfx1151"
  },
  "memory": {
    "profile": "balanced",
    "targetGiB": 96
  },
  "inference": {
    "lemonade": true,
    "apiHealthy": true,
    "defaultBackend": "llamacpp-rocm",
    "rocmBackendHealthy": true,
    "vulkanBackendHealthy": true
  },
  "boot": {
    "mode": "dual",
    "separatePhysicalDisks": true,
    "windowsDetected": true
  }
}
```

Do not promise this as a permanently frozen public schema in v0.1, but keep it clean enough for future tooling.

---

## 19. Security Defaults

### 19.1 Lemonade

Default:

```text
127.0.0.1:13305
```

No unauthenticated LAN exposure.

### 19.2 SSH

Do not enable SSH by default unless required by the selected profile.

If added:

```bash
./bootstrap.sh --ssh
```

should install/configure it conservatively.

Future remote-management support should prefer:

- authenticated APIs;
- firewall restrictions;
- LAN/VPN-only exposure;
- no default public listeners.

### 19.3 Privilege

Keep privileged operations inside Ansible tasks or small well-defined helpers.

Do not run the entire bootstrap as root if avoidable.

Use `sudo` only where required.

---

## 20. Versioning and Reproducibility

The installation command shown to normal users should reference a tagged release, not `main`.

Preferred:

```bash
curl -fsSL \
  https://raw.githubusercontent.com/<owner>/<repo>/v0.1.0/bootstrap.sh \
  | bash
```

Development usage may reference `main`.

Pin or constrain versions for components where upstream changes can break compatibility.

Keep versions/URLs in one place where practical, for example:

```text
ansible/group_vars/all.yml
```

Do not scatter hard-coded release numbers across roles.

The installer should report:

```text
Local AI Node version: v0.1.0
```

in diagnostics.

---

## 21. Logging

Store useful installation logs.

Suggested location:

```text
/var/log/local-ai-node/
```

At minimum capture:

- setup start/end;
- project version;
- detected hardware;
- selected profile;
- memory configuration;
- installed Lemonade version;
- selected backend;
- failed commands.

Do not log secrets, tokens, recovery keys, or credentials.

---

## 22. Error Handling

Fail early when a core assumption is violated.

Examples:

### Unsupported OS

```text
ERROR: Ubuntu 24.04 LTS is required for v0.1.
Detected: Fedora Linux 43.
```

### No AMD GPU

```text
ERROR: No supported AMD GPU was detected.
```

### ROCm fails but Vulkan works

```text
WARNING: ROCm backend failed validation.
Vulkan backend is healthy and has been selected instead.

System status: READY WITH WARNINGS
```

### Windows present on same physical disk

```text
NOTICE: Windows is installed on the same physical disk as Ubuntu.

Single-drive dual-boot automation is outside the v0.1 scope.
No boot configuration changes were made.
```

### TTM requires reboot

```text
Memory profile changed: 48 GiB → 96 GiB

A reboot is required before the new allocation is active.
```

---

## 23. Validation / Smoke Tests

The bootstrap is not complete until it validates the resulting machine.

At minimum:

### System

```text
OS supported
UEFI detected
AMD GPU detected
render device accessible
/dev/kfd accessible where required
```

### Vulkan

Run a minimal Vulkan device check and ensure the AMD GPU is visible.

### ROCm

Where applicable, verify that the GPU architecture is recognized by the installed runtime.

### Lemonade

Verify:

- process/service starts;
- local API responds;
- backend list is usable.

### Inference

Run a tiny model/inference smoke test or another backend-level test sufficient to prove that actual execution works.

Avoid downloading a huge model merely to run validation.

If Lemonade supplies a small/default test model or backend diagnostic, prefer that.

---

## 24. Development Rules for Codex

When implementing this project:

1. **Do not expand scope without an explicit requirement.**
2. Favor clear, boring code over clever shell tricks.
3. Keep `bootstrap.sh` small.
4. Put convergent system changes in Ansible.
5. Make every Ansible role idempotent.
6. Do not use destructive disk commands.
7. Never silently disable Secure Boot, TPM, BitLocker, or Windows security features.
8. Never expose an unauthenticated model server to the LAN by default.
9. Verify commands and package names against the current supported Ubuntu/AMD/Lemonade environment before adding them.
10. Prefer official upstream documentation over third-party guides for installation behavior.
11. Treat ROCm as preferred but not mandatory; Vulkan is a valid fallback.
12. Do not make LM Studio or Ollama dependencies of the base setup.
13. Keep hardware detection capability-based.
14. Any modification requiring reboot must be reported clearly.
15. Add diagnostics alongside every major system feature.
16. Avoid adding a custom GUI in v0.1.
17. Avoid model recommendation/download management in v0.1.
18. Avoid cluster/distributed inference support in v0.1.
19. Avoid single-drive dual-boot automation in v0.1.
20. Keep the reference machine working first before generalizing to other distributions.

---

## 25. Suggested Implementation Order

### Milestone 1 — Repository skeleton

Create:

- `bootstrap.sh`;
- Ansible playbook;
- preflight role;
- base role;
- initial `ai-node` CLI;
- README.

Acceptance:

```bash
./bootstrap.sh
```

can safely run on a fresh Ubuntu 24.04 test environment and report detected system information.

### Milestone 2 — AMD host validation

Implement:

- AMD GPU detection;
- `/dev/kfd` detection;
- render/video group validation;
- Vulkan validation;
- GPU architecture reporting.

Acceptance:

```bash
ai-node doctor
```

correctly describes the Framework Desktop hardware.

### Milestone 3 — Unified-memory configuration

Implement:

- installed RAM detection;
- balanced/large/maximum/system profiles;
- `amd-ttm` integration;
- reboot-required detection;
- idempotent configuration.

Acceptance on 128 GB reference machine:

```text
balanced → approximately 96 GiB
```

### Milestone 4 — Lemonade

Implement:

- Lemonade installation;
- service/startup configuration;
- localhost binding;
- API health check.

Acceptance:

```text
http://127.0.0.1:13305
```

responds successfully.

### Milestone 5 — Inference backends

Implement:

- ROCm llama.cpp backend;
- Vulkan llama.cpp backend;
- health checks;
- preferred/fallback selection.

Acceptance:

```text
ROCm healthy   → selected
ROCm unhealthy → Vulkan selected automatically
```

### Milestone 6 — Dual boot

Implement only non-destructive integration:

- Windows Boot Manager detection;
- physical-disk isolation check;
- UEFI entry reporting;
- optional GRUB Windows entry;
- boot diagnostics.

Acceptance:

- Ubuntu remains bootable;
- Windows remains directly bootable through UEFI;
- GRUB can offer Windows when dual-drive layout is detected;
- running setup repeatedly does not duplicate menu configuration.

### Milestone 7 — Final doctor + docs

Complete:

- human-readable doctor;
- JSON doctor;
- troubleshooting docs;
- installation docs;
- release/version reporting.

---

## 26. v0.1 Acceptance Criteria

A freshly installed supported machine is considered successfully configured when all of the following are true:

- [ ] Ubuntu 24.04.4 LTS Desktop is running.
- [ ] UEFI mode is detected.
- [ ] AMD GPU is detected.
- [ ] Vulkan sees the AMD GPU.
- [ ] Required AMD compute device permissions are functional.
- [ ] The requested TTM memory profile is configured.
- [ ] Lemonade Server is installed.
- [ ] Lemonade is reachable on localhost.
- [ ] At least one hardware-accelerated llama.cpp backend is healthy.
- [ ] ROCm is preferred when healthy.
- [ ] Vulkan is available as fallback.
- [ ] `ai-node doctor` produces useful output.
- [ ] `ai-node doctor --json` works.
- [ ] Running the bootstrap again is safe and mostly/no-op.
- [ ] Ubuntu-only installations remain supported.
- [ ] Two-drive Windows/Ubuntu installations are detected safely.
- [ ] No Windows partitions are modified.
- [ ] No security features are silently disabled.
- [ ] No inference API is unintentionally exposed to the LAN.

---

## 27. Explicit Non-Goals for v0.1

Do **not** implement:

- automatic Ubuntu installation;
- custom Ubuntu images;
- Windows installation automation;
- single-drive dual boot;
- partition resizing;
- disk formatting;
- VM management;
- GPU clustering;
- distributed inference;
- model recommendation;
- automatic downloading of large models;
- model benchmarking suites;
- IDE extension setup;
- VS Code configuration;
- Node.js project setup;
- Agent Harness setup;
- Open WebUI;
- LM Studio;
- Ollama;
- a command-center web application;
- remote fleet management;
- NPU support;
- general-purpose distro support.

These may be added only after the core host setup is proven reliable.

---

## 28. Future Direction

Once v0.1 is stable, likely follow-up areas are:

### v0.2-ish

- `ai-node boot next windows`;
- optional LM Studio;
- optional Ollama;
- optional Open WebUI;
- SSH / LAN setup profile;
- Ubuntu 26.04 validation;
- support for additional Ryzen AI Max devices;
- standardized benchmark command.

### Later

- developer profile with full ROCm SDK;
- vLLM;
- NPU workloads where beneficial;
- centralized node discovery;
- command-center web application;
- metrics collection;
- multi-node/distributed inference;
- single-drive dual boot if there is a compelling need;
- custom installer/image generation.

Do not optimize v0.1 around these future ideas.

---

## 29. Desired End State

For a new compatible machine, the complete workflow should eventually feel like:

```text
Install Ubuntu Desktop
        │
        ▼
Run one bootstrap command
        │
        ▼
Choose:
  Workstation
  Balanced memory
        │
        ▼
Setup
        │
        ▼
Reboot if requested
        │
        ▼
ai-node doctor
        │
        ▼
READY
```

For a two-drive Windows machine:

```text
Install Windows on drive A
        │
        ▼
Install Ubuntu on drive B
        │
        ▼
Run one bootstrap command
        │
        ▼
Dual boot detected automatically
        │
        ▼
AI environment configured
        │
        ▼
ai-node doctor
        │
        ▼
READY
```

The key product property is not maximum benchmark performance.

It is:

> **A local-AI workstation that can be rebuilt confidently, diagnosed easily, and reproduced on the next compatible machine with minimal effort.**
