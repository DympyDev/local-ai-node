# Troubleshooting

Start with:

```bash
ai-node doctor
ai-node doctor --json
```

## Exit codes

| Code | Meaning |
| ---: | --- |
| 0 | Ready |
| 1 | Ready with warnings |
| 2 | A required component failed |
| 3 | Unsupported host OS |
| 4 | Reboot required |

## Setup logs

Each run writes `/var/log/local-ai-node/setup-<UTC timestamp>.log`. The stable
summary is `/var/log/local-ai-node/install-summary.txt`.

```bash
sudo ls -lt /var/log/local-ai-node
sudo less /var/log/local-ai-node/setup-20260815T120000Z.log
```

Replace the timestamp with one shown by the preceding `sudo ls` command.

## Reboot remains required

Inspect the reason and active TTM allocation:

```bash
ls -l /var/lib/local-ai-node/reboot-required.d
ai-node memory status
amd-ttm
```

If the active value does not change after reboot, inspect
`/etc/modprobe.d/ttm.conf`, the running kernel, and `journalctl -k` for TTM or
amdgpu messages. Do not add legacy `amdgpu.gttsize` arguments; the project uses
AMD's current helper deliberately.

## Vulkan fails

```bash
groups
ls -l /dev/dri /dev/kfd
vulkaninfo --summary
lspci -nnk | less
```

Log out and back in if the bootstrap just added `render` and `video` group
membership. The bootstrap itself validates access through a fresh `runuser`
session, so a group update does not require rebooting.

## Lemonade fails

```bash
sudo systemctl status lemond --no-pager
sudo journalctl -u lemond --no-pager -n 200
curl -f http://127.0.0.1:13305/live
curl -f http://127.0.0.1:13305/v1/system-info | jq
```

Confirm that port 13305 is loopback-only:

```bash
ss -ltn | grep 13305
```

The only expected address is `127.0.0.1:13305`. Wildcard addresses such as
`0.0.0.0:13305`, `*:13305`, and `[::]:13305`, as well as an explicit LAN
address, fail readiness checks.

## ROCm fails but Vulkan works

This is a supported degraded state. `ai-node doctor` exits `1`, Lemonade uses
Vulkan, and the workstation remains usable. Inspect `journalctl -u lemond` and
the backend state returned by `/v1/system-info` before retrying the bootstrap.

## Windows is detected but GRUB is unchanged

Run `ai-node boot status`. Integration is intentionally skipped unless the
Windows EFI partition and Ubuntu root resolve to different physical disks. The
Windows firmware entry remains directly bootable. Never force integration for
an ambiguous or same-drive layout.
