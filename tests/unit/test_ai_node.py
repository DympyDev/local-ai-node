import importlib.machinery
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock


SCRIPT = Path(__file__).parents[2] / "bin" / "ai-node"
loader = importlib.machinery.SourceFileLoader("ai_node", str(SCRIPT))
spec = importlib.util.spec_from_loader(loader.name, loader)
ai_node = importlib.util.module_from_spec(spec)
loader.exec_module(ai_node)


class AiNodeTests(unittest.TestCase):
    def make_root(self, ubuntu=True):
        temporary = tempfile.TemporaryDirectory()
        root = Path(temporary.name)
        (root / "etc").mkdir()
        (root / "proc").mkdir()
        (root / "dev/dri").mkdir(parents=True)
        (root / "sys/firmware/efi").mkdir(parents=True)
        (root / "etc/os-release").write_text(
            'ID=ubuntu\nVERSION_ID="24.04"\nPRETTY_NAME="Ubuntu 24.04.4 LTS"\n'
            if ubuntu
            else 'ID=fedora\nVERSION_ID="43"\nPRETTY_NAME="Fedora 43"\n',
            encoding="utf-8",
        )
        (root / "proc/meminfo").write_text("MemTotal:       131072000 kB\n", encoding="utf-8")
        (root / "proc/cpuinfo").write_text(
            "model name : AMD Ryzen AI Max+ 395\n", encoding="utf-8"
        )
        return temporary, root

    def test_unsupported_os_uses_exit_code_three(self):
        temporary, root = self.make_root(ubuntu=False)
        self.addCleanup(temporary.cleanup)
        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False), mock.patch.object(
            ai_node, "command_output", return_value=""
        ), mock.patch.object(ai_node, "api_healthy", return_value=False), mock.patch.object(
            ai_node.shutil, "which", return_value=None
        ):
            data = ai_node.diagnostic()
        self.assertFalse(data["system"]["supported"])
        self.assertEqual(ai_node.EXIT_UNSUPPORTED, ai_node.exit_code(data))

    def test_json_shape_and_hardware_detection(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)
        (root / "dev/dri/renderD128").touch()
        (root / "dev/kfd").touch()

        def output(argv, timeout=5):
            outputs = {
                "lspci": "03:00.0 VGA compatible controller: Advanced Micro Devices, Inc. [AMD/ATI] Radeon 8060S",
                "vulkaninfo": "GPU0: AMD Radeon 8060S",
                "rocminfo": "Agent 2 Name: gfx1151",
                "mokutil": "SecureBoot enabled",
                "efibootmgr": "Boot0001* Windows Boot Manager",
                "systemctl": "active",
                "ss": "LISTEN 0 4096 127.0.0.1:13305 0.0.0.0:*",
                "lemonade": "lemonade version 11.6.0",
            }
            return outputs.get(argv[0], "")

        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False), mock.patch.object(
            ai_node, "command_output", side_effect=output
        ), mock.patch.object(ai_node, "api_healthy", return_value=True), mock.patch.object(
            ai_node, "current_groups", return_value={"render", "video"}
        ), mock.patch.object(ai_node.shutil, "which", return_value="/usr/bin/tool"):
            data = ai_node.diagnostic()

        self.assertEqual(1, data["schemaVersion"])
        self.assertEqual("gfx1151", data["hardware"]["architecture"])
        self.assertEqual(125.0, data["hardware"]["memoryGiB"])
        self.assertTrue(data["amd"]["vulkanHealthy"])
        self.assertFalse(data["boot"]["windowsDetected"])
        self.assertTrue(data["boot"]["windowsEfiEntry"])
        self.assertEqual("single", data["boot"]["mode"])
        self.assertIn(
            "stale Windows UEFI entry does not resolve to an installed disk",
            data["warnings"],
        )
        self.assertTrue(data["inference"]["serviceRunning"])
        self.assertTrue(data["inference"]["localhostOnly"])
        self.assertFalse(data["ready"])
        self.assertIn(
            "no validated hardware-accelerated inference backend",
            data["failures"],
        )
        json.dumps(data)

    def test_required_failure_takes_precedence_over_pending_reboot(self):
        data = {
            "system": {"supported": True},
            "memory": {"pendingReboot": True},
            "failures": ["not configured"],
            "warnings": [],
        }
        self.assertEqual(ai_node.EXIT_FAILED, ai_node.exit_code(data))

    def test_pending_reboot_uses_exit_four_without_failures(self):
        data = {
            "system": {"supported": True},
            "memory": {"pendingReboot": True},
            "failures": [],
            "warnings": ["ROCm backend is unavailable"],
        }
        self.assertEqual(ai_node.EXIT_REBOOT_REQUIRED, ai_node.exit_code(data))

    def test_vulkan_requires_an_amd_device(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)
        (root / "dev/dri/renderD128").touch()

        def output(argv, timeout=5):
            outputs = {
                "lspci": "03:00.0 VGA compatible controller: AMD Radeon 8060S",
                "vulkaninfo": "GPU0: llvmpipe (LLVM software rasterizer)",
            }
            return outputs.get(argv[0], "")

        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False), mock.patch.object(
            ai_node, "command_output", side_effect=output
        ), mock.patch.object(ai_node, "api_healthy", return_value=False), mock.patch.object(
            ai_node.shutil, "which", return_value=None
        ):
            data = ai_node.diagnostic()

        self.assertFalse(data["amd"]["vulkanHealthy"])
        self.assertIn("Vulkan AMD device validation failed", data["failures"])

    def test_active_ttm_gib_reads_kernel_pages(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)
        parameter = root / "sys/module/ttm/parameters"
        parameter.mkdir(parents=True)
        (parameter / "pages_limit").write_text("25165824\n", encoding="utf-8")
        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False):
            self.assertEqual(96.0, ai_node.active_ttm_gib())

    def test_memory_state_and_reboot_reason_are_reported(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)
        state_dir = root / "var/lib/local-ai-node"
        reboot_dir = state_dir / "reboot-required.d"
        reboot_dir.mkdir(parents=True)
        (state_dir / "memory.json").write_text(
            json.dumps({"profile": "balanced", "targetGiB": 96, "managed": True}),
            encoding="utf-8",
        )
        (reboot_dir / "memory").write_text("changed\n", encoding="utf-8")
        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False), mock.patch.object(
            ai_node, "command_output", return_value=""
        ), mock.patch.object(ai_node, "api_healthy", return_value=False), mock.patch.object(
            ai_node.shutil, "which", return_value=None
        ):
            data = ai_node.diagnostic()
        self.assertEqual(96, data["memory"]["targetGiB"])
        self.assertEqual(["memory"], data["memory"]["rebootReasons"])
        self.assertEqual(ai_node.EXIT_FAILED, ai_node.exit_code(data))

    def test_wildcard_lemonade_listener_is_a_failure(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)

        def output(argv, timeout=5):
            outputs = {
                "systemctl": "active",
                "ss": "LISTEN 0 4096 0.0.0.0:13305 0.0.0.0:*",
            }
            return outputs.get(argv[0], "")

        def installed(command):
            return f"/usr/bin/{command}" if command in {"lemond", "lemonade"} else None

        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False), mock.patch.object(
            ai_node, "command_output", side_effect=output
        ), mock.patch.object(ai_node, "api_healthy", return_value=True), mock.patch.object(
            ai_node.shutil, "which", side_effect=installed
        ):
            data = ai_node.diagnostic()

        self.assertFalse(data["inference"]["localhostOnly"])
        self.assertIn(
            "Lemonade API is exposed on a non-loopback network address",
            data["failures"],
        )

    def test_explicit_lan_lemonade_listener_is_a_failure(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)

        def output(argv, timeout=5):
            outputs = {
                "systemctl": "active",
                "ss": "LISTEN 0 4096 192.168.1.25:13305 0.0.0.0:*",
                "lemonade": "lemonade version 11.6.0",
            }
            return outputs.get(argv[0], "")

        def installed(command):
            return f"/usr/bin/{command}" if command in {"lemond", "lemonade"} else None

        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False), mock.patch.object(
            ai_node, "command_output", side_effect=output
        ), mock.patch.object(ai_node, "api_healthy", return_value=True), mock.patch.object(
            ai_node.shutil, "which", side_effect=installed
        ):
            data = ai_node.diagnostic()

        self.assertFalse(data["inference"]["localhostOnly"])
        self.assertIn(
            "Lemonade API is exposed on a non-loopback network address",
            data["failures"],
        )

    def test_backend_smoke_state_drives_readiness(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)
        (root / "dev/dri/renderD128").touch()
        (root / "dev/kfd").touch()
        state_dir = root / "var/lib/local-ai-node"
        state_dir.mkdir(parents=True)
        (state_dir / "backends.json").write_text(
            json.dumps(
                {
                    "defaultBackend": "llamacpp-rocm",
                    "rocmHealthy": True,
                    "vulkanHealthy": True,
                    "gpuArchitecture": "gfx1151",
                }
            ),
            encoding="utf-8",
        )

        def output(argv, timeout=5):
            outputs = {
                "lspci": "03:00.0 VGA compatible controller: AMD Radeon 8060S",
                "vulkaninfo": "GPU0: AMD Radeon 8060S",
                "systemctl": "active",
                "ss": "LISTEN 0 4096 127.0.0.1:13305 0.0.0.0:*",
                "lemonade": "lemonade version 11.6.0",
            }
            return outputs.get(argv[0], "")

        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False), mock.patch.object(
            ai_node, "command_output", side_effect=output
        ), mock.patch.object(ai_node, "api_healthy", return_value=True), mock.patch.object(
            ai_node, "current_groups", return_value={"render", "video"}
        ), mock.patch.object(ai_node.shutil, "which", return_value="/usr/bin/tool"):
            data = ai_node.diagnostic()

        self.assertEqual("gfx1151", data["hardware"]["architecture"])
        self.assertEqual("llamacpp-rocm", data["inference"]["defaultBackend"])
        self.assertNotIn("no validated hardware-accelerated inference backend", data["failures"])

    def test_vulkan_inference_is_required_even_when_rocm_is_healthy(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)
        (root / "dev/dri/renderD128").touch()
        state_dir = root / "var/lib/local-ai-node"
        state_dir.mkdir(parents=True)
        (state_dir / "backends.json").write_text(
            json.dumps(
                {
                    "defaultBackend": "llamacpp-rocm",
                    "rocmHealthy": True,
                    "vulkanHealthy": False,
                }
            ),
            encoding="utf-8",
        )

        def output(argv, timeout=5):
            outputs = {
                "lspci": "03:00.0 VGA compatible controller: AMD Radeon 8060S",
                "vulkaninfo": "GPU0: AMD Radeon 8060S",
                "systemctl": "active",
                "ss": "LISTEN 0 4096 127.0.0.1:13305 0.0.0.0:*",
                "lemonade": "lemonade version 11.6.0",
            }
            return outputs.get(argv[0], "")

        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False), mock.patch.object(
            ai_node, "command_output", side_effect=output
        ), mock.patch.object(ai_node, "api_healthy", return_value=True), mock.patch.object(
            ai_node, "current_groups", return_value={"render", "video"}
        ), mock.patch.object(ai_node.shutil, "which", return_value="/usr/bin/tool"):
            data = ai_node.diagnostic()

        self.assertFalse(data["ready"])
        self.assertIn("Vulkan inference fallback failed validation", data["failures"])

    def test_boot_detection_proves_separate_physical_disks(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)

        def output(argv, timeout=5):
            if argv[0] == "efibootmgr":
                return (
                    "Boot0001* ubuntu HD(1,GPT,aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,0x800,0x100000)\n"
                    "Boot0002* Windows Boot Manager HD(1,GPT,bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb,0x800,0x100000)"
                )
            if argv[0] == "findmnt":
                return "/dev/mapper/ubuntu--vg-root"
            if argv[0] == "blkid":
                return "/dev/nvme0n1p1"
            if argv[0] == "lsblk" and argv[-1] == "/dev/mapper/ubuntu--vg-root":
                return "/dev/mapper/ubuntu--vg-root lvm\n/dev/nvme1n1p3 part\n/dev/nvme1n1 disk"
            if argv[0] == "lsblk" and argv[-1] == "/dev/nvme0n1p1":
                return "/dev/nvme0n1p1 part\n/dev/nvme0n1 disk"
            return ""

        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False), mock.patch.object(
            ai_node, "command_output", side_effect=output
        ):
            boot = ai_node.boot_diagnostic()

        self.assertEqual("dual", boot["mode"])
        self.assertEqual("/dev/nvme1n1", boot["ubuntuDisk"])
        self.assertEqual("/dev/nvme0n1", boot["windowsDisk"])
        self.assertTrue(boot["separatePhysicalDisks"])

    def test_boot_detection_rejects_same_physical_disk(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)

        def output(argv, timeout=5):
            if argv[0] == "efibootmgr":
                return "Boot0002* Windows Boot Manager HD(1,GPT,bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb,0x800,0x100000)"
            if argv[0] == "findmnt":
                return "/dev/nvme0n1p3"
            if argv[0] == "blkid":
                return "/dev/nvme0n1p1"
            if argv[0] == "lsblk":
                return f"{argv[-1]} part\n/dev/nvme0n1 disk"
            return ""

        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False), mock.patch.object(
            ai_node, "command_output", side_effect=output
        ):
            boot = ai_node.boot_diagnostic()

        self.assertEqual("unsupported-single-drive-dual-boot", boot["mode"])
        self.assertFalse(boot["separatePhysicalDisks"])

    def test_boot_detection_treats_unresolved_windows_entry_as_stale(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)
        state_dir = root / "var/lib/local-ai-node"
        state_dir.mkdir(parents=True)
        (state_dir / "boot.json").write_text(
            json.dumps(
                {
                    "mode": "windows-layout-unverified",
                    "windowsDetected": True,
                    "windowsEfiEntry": True,
                    "ubuntuDisk": "/dev/nvme0n1",
                    "windowsDisk": None,
                    "windowsEfiPartition": None,
                    "separatePhysicalDisks": None,
                }
            ),
            encoding="utf-8",
        )

        def output(argv, timeout=5):
            if argv[0] == "efibootmgr":
                return (
                    "Boot0001* ubuntu HD(1,GPT,aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,0x800,0x100000)\n"
                    "Boot0002* Windows Boot Manager HD(1,GPT,bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb,0x800,0x100000)"
                )
            if argv[0] == "findmnt":
                return "/dev/nvme0n1p3"
            if argv[0] == "blkid":
                return ""
            if argv[0] == "lsblk" and argv[-1] == "/dev/nvme0n1p3":
                return "/dev/nvme0n1p3 part\n/dev/nvme0n1 disk"
            return ""

        with mock.patch.dict(
            "os.environ", {"AI_NODE_ROOT": str(root)}, clear=False
        ), mock.patch.object(ai_node, "command_output", side_effect=output):
            boot = ai_node.boot_diagnostic()

        self.assertEqual("single", boot["mode"])
        self.assertFalse(boot["windowsDetected"])
        self.assertTrue(boot["windowsEfiEntry"])
        self.assertEqual("/dev/nvme0n1", boot["ubuntuDisk"])
        self.assertIsNone(boot["windowsDisk"])
        self.assertIsNone(boot["separatePhysicalDisks"])

    def test_boot_detection_uses_persisted_root_state_when_efi_query_fails(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)
        state_dir = root / "var/lib/local-ai-node"
        state_dir.mkdir(parents=True)
        expected = {
            "mode": "dual",
            "windowsDetected": True,
            "windowsEfiEntry": True,
            "ubuntuEfiEntry": True,
            "ubuntuDisk": "/dev/nvme1n1",
            "windowsDisk": "/dev/nvme0n1",
            "windowsEfiPartition": "/dev/nvme0n1p1",
            "separatePhysicalDisks": True,
            "integrationConfigured": True,
        }
        (state_dir / "boot.json").write_text(json.dumps(expected), encoding="utf-8")

        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False), mock.patch.object(
            ai_node,
            "command_output",
            return_value="efibootmgr: EFI variables are not supported",
        ):
            boot = ai_node.boot_diagnostic()

        self.assertEqual(expected, boot)

    def test_boot_detection_uses_persisted_state_when_disk_mapping_is_denied(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)
        state_dir = root / "var/lib/local-ai-node"
        state_dir.mkdir(parents=True)
        expected = {
            "mode": "dual",
            "windowsDetected": True,
            "windowsEfiEntry": True,
            "ubuntuEfiEntry": True,
            "ubuntuDisk": "/dev/nvme1n1",
            "windowsDisk": "/dev/nvme0n1",
            "windowsEfiPartition": "/dev/nvme0n1p1",
            "separatePhysicalDisks": True,
            "integrationConfigured": True,
        }
        (state_dir / "boot.json").write_text(json.dumps(expected), encoding="utf-8")

        def output(argv, timeout=5):
            if argv[0] == "efibootmgr":
                return (
                    "Boot0001* ubuntu HD(1,GPT,aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,0x800,0x100000)\n"
                    "Boot0002* Windows Boot Manager HD(1,GPT,bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb,0x800,0x100000)"
                )
            if argv[0] == "blkid":
                return "blkid: permission denied"
            if argv[0] == "findmnt":
                return "/dev/nvme1n1p3"
            if argv[0] == "lsblk" and argv[-1] == "/dev/nvme1n1p3":
                return "/dev/nvme1n1p3 part\n/dev/nvme1n1 disk"
            return ""

        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False), mock.patch.object(
            ai_node, "command_output", side_effect=output
        ):
            boot = ai_node.boot_diagnostic()

        self.assertEqual(expected, boot)

    def test_complete_reference_fixture_is_ready(self):
        temporary, root = self.make_root()
        self.addCleanup(temporary.cleanup)
        (root / "dev/dri/renderD128").touch()
        (root / "dev/kfd").touch()
        (root / "dev/tpmrm0").touch()
        parameter = root / "sys/module/ttm/parameters"
        parameter.mkdir(parents=True)
        (parameter / "pages_limit").write_text("25165824\n", encoding="utf-8")
        state_dir = root / "var/lib/local-ai-node"
        state_dir.mkdir(parents=True)
        (state_dir / "memory.json").write_text(
            json.dumps({"profile": "balanced", "targetGiB": 96, "managed": True}),
            encoding="utf-8",
        )
        (state_dir / "backends.json").write_text(
            json.dumps(
                {
                    "defaultBackend": "llamacpp-rocm",
                    "rocmHealthy": True,
                    "vulkanHealthy": True,
                    "gpuArchitecture": "gfx1151",
                }
            ),
            encoding="utf-8",
        )

        def output(argv, timeout=5):
            outputs = {
                "lspci": "03:00.0 VGA compatible controller: AMD Radeon 8060S",
                "vulkaninfo": "GPU0: AMD Radeon 8060S",
                "mokutil": "SecureBoot enabled",
                "systemctl": "active",
                "ss": "LISTEN 0 4096 127.0.0.1:13305 0.0.0.0:*",
                "lemonade": "lemonade version 11.6.0",
                "amd-ttm": "amd-ttm 0.2.20",
                "efibootmgr": "Boot0001* ubuntu HD(1,GPT,aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa,0x800,0x100000)",
                "findmnt": "/dev/nvme1n1p3",
                "lsblk": "/dev/nvme1n1p3 part\n/dev/nvme1n1 disk",
            }
            return outputs.get(argv[0], "")

        with mock.patch.dict("os.environ", {"AI_NODE_ROOT": str(root)}, clear=False), mock.patch.object(
            ai_node, "command_output", side_effect=output
        ), mock.patch.object(ai_node, "api_healthy", return_value=True), mock.patch.object(
            ai_node, "current_groups", return_value={"render", "video"}
        ), mock.patch.object(ai_node.shutil, "which", return_value="/usr/bin/tool"):
            data = ai_node.diagnostic()

        self.assertTrue(data["ready"])
        self.assertEqual([], data["warnings"])
        self.assertEqual([], data["failures"])
        self.assertEqual(ai_node.EXIT_READY, ai_node.exit_code(data))


if __name__ == "__main__":
    unittest.main()
