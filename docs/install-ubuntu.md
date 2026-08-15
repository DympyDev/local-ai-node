# Install Ubuntu 24.04 LTS

Local AI Node v0.1 targets Ubuntu 24.04.4 LTS Desktop on a UEFI system with an
AMD GPU. The normal Ubuntu installer remains responsible for disks and the OS;
the bootstrap never partitions or formats storage.

## Firmware preparation

- Enable UEFI boot and disable Legacy/CSM mode.
- Keep Secure Boot enabled.
- Keep TPM enabled.
- Set the dedicated/UMA graphics reservation to the smallest practical value,
  normally 512 MiB. Linux will use TTM for the larger shared allocation.
- For Windows dual boot, follow [`install-dualboot.md`](install-dualboot.md)
  and install each OS to a different physical drive.

## Ubuntu installation

1. Install Ubuntu 24.04.4 LTS Desktop normally.
2. Apply all Ubuntu updates and reboot if Ubuntu requests it.
3. Open a terminal as the normal desktop user.
4. Clone the repository and run:

   ```bash
   chmod +x bootstrap.sh bin/ai-node
   ./bootstrap.sh
   ```

5. Accept the recommended `workstation`, `balanced`, and `auto` settings, or
   use non-interactive flags:

   ```bash
   ./bootstrap.sh \
     --profile workstation \
     --memory balanced \
     --boot auto \
     --yes
   ```

6. When setup exits with code `4`, reboot and run the bootstrap once more. The
   second run verifies the active TTM allocation and reruns the inference smoke
   tests.
7. Run `ai-node doctor`. Exit code `0` means ready; exit code `1` means the
   workstation is usable with warnings, commonly because ROCm fell back to
   Vulkan.

Setup downloads the 0.38 GB Qwen3 smoke-test model. The ROCm backend bundle can
be several gigabytes because Lemonade supplies its own compatible userspace
runtime; Local AI Node does not install the complete system ROCm SDK.
