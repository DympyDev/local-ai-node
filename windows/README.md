# Windows dual-boot preparation

These optional scripts perform non-destructive interoperability checks before
Ubuntu is installed on a second physical drive.

Run PowerShell as Administrator, then execute:

```powershell
.\prepare-dualboot.ps1
.\doctor.ps1
.\doctor.ps1 -Json
```

`prepare-dualboot.ps1 -SetUtcClock` is the only mode that changes Windows. It
sets `RealTimeIsUniversal=1` so Windows and Linux interpret the hardware clock
as UTC. Neither script changes partitions, BitLocker, Secure Boot, TPM, or the
Windows bootloader.

Back up the BitLocker recovery key outside the machine before installing
Ubuntu. Install Ubuntu to the other physical drive and let it create its own
EFI System Partition.
