# Local AI Node

Local AI Node is a reproducible setup project for Ubuntu 24.04 LTS local-AI
workstations built around AMD Ryzen AI hardware. The project is in early v0.1
development and implements the complete v0.1 workstation flow for validation
on the reference Framework Desktop.

## Implemented milestones

The repository foundation includes:

- a thin, rerunnable `bootstrap.sh`;
- an Ansible playbook with preflight, base, and diagnostic roles;
- strict Ubuntu 24.04 host validation;
- installation of a small baseline package set;
- a read-only `ai-node` diagnostic command with human and JSON output;
- no disk partitioning, firmware changes, or unauthenticated LAN listeners.

AMD host validation now also:

- requires an AMD display controller and DRM render device;
- installs Ubuntu's Vulkan validation tooling;
- grants the invoking user membership in the standard `render` and `video`
  groups;
- runs `vulkaninfo --summary` as that user and requires an AMD device;
- reports `/dev/kfd` separately so ROCm availability does not hide a healthy
  Vulkan fallback.

Unified-memory management now installs the pinned AMD `amd-ttm` helper and
supports `balanced`, `large`, `maximum`, `system`, and explicit GiB profiles.
The balanced default targets 75% of nominal installed RAM (96 GiB on a 128 GiB
machine). A changed setting exits with code `4` until rebooted; `--reboot`
allows the bootstrap to perform that reboot explicitly.

Lemonade Server is installed from its official stable Ubuntu PPA, constrained
to the validated `11.x` release series, enabled as the system `lemond` service,
and explicitly bound to `127.0.0.1:13305`. Setup verifies both the liveness and
models endpoints and refuses every non-loopback listener on the API port.

Lemonade installs both ROCm and Vulkan llama.cpp backends. Setup downloads the
0.38 GB `Qwen3-0.6B-GGUF` model and performs a real load and chat completion on
each installed backend. ROCm is selected when that execution succeeds;
otherwise a healthy Vulkan backend becomes the default and ROCm is reported as
a warning.

Two-drive dual boot is detected from UEFI and block-device topology rather than
filesystem labels. When Windows and Ubuntu are conclusively on separate disks,
the bootstrap enables `os-prober` through a dedicated GRUB drop-in and verifies
the generated Windows entry. Ambiguous and single-drive layouts are left
untouched, and the native Windows UEFI entry is never changed. See
[`docs/install-dualboot.md`](docs/install-dualboot.md).

If group membership changes, log out and back in before running GPU tools
manually.

## Run locally

On a fresh Ubuntu 24.04 LTS Desktop installation:

```bash
chmod +x bootstrap.sh bin/ai-node
./bootstrap.sh
```

For a non-interactive run:

```bash
./bootstrap.sh --profile workstation --memory balanced --boot auto --yes
```

The bootstrap installs Ubuntu's `ansible-core` package if necessary and then
runs the local playbook. It must be run as a normal user with sudo access.

For a tagged release, the same thin script supports piped setup when given the
repository URL. Replace the placeholder after publishing the repository:

```bash
curl -fsSL https://raw.githubusercontent.com/<owner>/<repo>/v0.1.0/bootstrap.sh \
  | AI_NODE_REPOSITORY=https://github.com/<owner>/<repo> \
    AI_NODE_VERSION=v0.1.0 bash
```

Setup logs are written under `/var/log/local-ai-node/`. They include the
selected profile, detected CPU/RAM, Ansible output, failed command, and final
exit status; secrets and credentials are not accepted as bootstrap arguments.

## Diagnostics

```bash
ai-node status
ai-node doctor
ai-node doctor --json
ai-node memory status
ai-node boot status
```

Doctor exit codes are `0` for ready, `1` for usable with warnings, `2` for a
required component failure, `3` for an unsupported host, and `4` when a reboot
is required.

## Development checks

```bash
python3 -m unittest discover -s tests/unit -v
ansible-playbook --syntax-check -i ansible/inventory.local.yml ansible/playbook.yml
```

See [LOCAL_AI_NODE_SPEC.md](LOCAL_AI_NODE_SPEC.md) for the complete scope and
milestone plan.

Additional documentation:

- [Ubuntu installation](docs/install-ubuntu.md)
- [Framework acceptance run](docs/acceptance.md)
- [Two-drive dual boot](docs/install-dualboot.md)
- [Architecture](docs/architecture.md)
- [Troubleshooting](docs/troubleshooting.md)
