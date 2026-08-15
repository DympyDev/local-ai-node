# Two-drive Windows and Ubuntu installation

Local AI Node supports dual boot only when Windows and Ubuntu occupy different
physical drives.

1. Keep UEFI, Secure Boot, and TPM enabled in firmware.
2. Install Windows 11 to the first NVMe and allow Windows Setup to own it.
3. Back up the BitLocker recovery key outside the machine.
4. Optionally run the read-only helpers in `windows/`.
5. Install Ubuntu 24.04 LTS Desktop to the second NVMe and allow Ubuntu to own
   that drive, including its EFI System Partition.
6. Boot Ubuntu through its UEFI entry and run `./bootstrap.sh`.

The bootstrap resolves Windows Boot Manager's GPT partition UUID to a physical
disk and independently resolves Ubuntu's root filesystem to its physical disk.
It enables `os-prober` only when those disks are conclusively different. If the
layout is ambiguous or both systems share a disk, it reports the condition and
does not modify GRUB.

A Windows Boot Manager firmware entry can remain after Windows or its disk is
removed. An entry whose GPT partition UUID no longer resolves is reported as
stale and is not treated as an installed Windows layout.

The native Windows UEFI entry remains intact and directly bootable. The project
does not resize partitions, change BitLocker, or alter the firmware boot order.
