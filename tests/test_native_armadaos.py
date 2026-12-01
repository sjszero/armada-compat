"""Native bootc paths and executed, unprivileged tool registration regressions."""

import hashlib
import io
import os
import pwd
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "py_modules"))
from armada_compat import native
from armada_compat.steam import Steam, discover_root
from armada_compat.tools import Tools


class NativeArmadaOS(unittest.TestCase):
    def setUp(self):
        cache = ROOT / ".test-cache"
        cache.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=cache, prefix="native-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / "armada"
        self.steam_root = self.home / ".local/share/Steam"
        (self.steam_root / "steamapps").mkdir(parents=True)
        self.target = self.root / "managed"
        for name, value in [
            ("MANAGED_TOOLS", self.target),
            ("SYSTEM_TOOLS", self.root / "system"),
        ]:
            mocked = patch("armada_compat.tools." + name, value)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.steam = Steam(self.steam_root)
        self.tools = Tools(self.steam, self.root / "state")
        self.tool = self.target / "armada-cachyos-test-123"

    def test_native_default_uses_armada_home(self):
        with patch("armada_compat.steam.NATIVE_HOME", self.home):
            self.assertEqual(discover_root(), self.steam_root)

    def test_dot_steam_alias_is_resolved(self):
        alternate = self.home / "custom-steam"
        (alternate / "steamapps").mkdir(parents=True)
        (self.steam_root / "steamapps").rmdir()
        (self.home / ".steam").mkdir()
        (self.home / ".steam/root").symlink_to(alternate, target_is_directory=True)
        self.assertEqual(discover_root(self.home), alternate)

    def test_missing_native_steam_fails_clearly(self):
        with self.assertRaisesRegex(RuntimeError, "armada"):
            discover_root(self.root / "not-installed")

    def test_logs_use_steam_owner_home(self):
        log = self.home / "steam-42.log"
        log.write_text("native log")
        self.steam.home = self.home
        self.assertIn(log, self.steam.proton_logs("42"))

    def test_native_target_is_writable_var_not_usr(self):
        self.assertEqual(native.MANAGED_TOOLS, Path("/var/lib/armada-compat-tools"))
        self.assertEqual(self.tools.target, self.target)
        self.assertTrue(self.tools.native_target)

    def test_register_and_remove_as_real_steam_owner(self):
        result = native.register_tool(self.steam_root, self.tool)
        link = Path(result["path"])
        self.assertTrue(result["created"])
        self.assertEqual(link.lstat().st_uid, self.steam_root.stat().st_uid)
        self.assertEqual(os.readlink(link), str(self.tool))
        self.assertFalse(native.register_tool(self.steam_root, self.tool)["created"])
        native.register_tool(self.steam_root, self.tool, remove=True)
        self.assertFalse(link.is_symlink())

    def test_existing_file_is_not_overwritten(self):
        parent = self.steam_root / "compatibilitytools.d"
        parent.mkdir()
        conflict = parent / self.tool.name
        conflict.write_text("keep")
        with self.assertRaisesRegex(ValueError, "refusing overwrite"):
            native.register_tool(self.steam_root, self.tool)
        self.assertEqual(conflict.read_text(), "keep")

    def test_existing_other_link_is_not_overwritten(self):
        parent = self.steam_root / "compatibilitytools.d"
        parent.mkdir()
        conflict = parent / self.tool.name
        conflict.symlink_to(self.root / "other")
        with self.assertRaises(ValueError):
            native.register_tool(self.steam_root, self.tool)
        self.assertEqual(os.readlink(conflict), str(self.root / "other"))

    def test_symlinked_registration_directory_is_refused(self):
        outside = self.root / "outside"
        outside.mkdir()
        (self.steam_root / "compatibilitytools.d").symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            native.register_tool(self.steam_root, self.tool)
        self.assertEqual(list(outside.iterdir()), [])

    def test_cleanup_preserves_replaced_link(self):
        result = native.register_tool(self.steam_root, self.tool)
        link = Path(result["path"])
        link.unlink()
        link.symlink_to(self.root / "replacement")
        native.register_tool(self.steam_root, self.tool, remove=True)
        self.assertEqual(os.readlink(link), str(self.root / "replacement"))

    def test_registration_drops_root_credentials(self):
        account = pwd.getpwuid(self.steam_root.stat().st_uid)
        with (
            patch("armada_compat.native.os.geteuid", return_value=0),
            patch(
                "armada_compat.native.subprocess.run",
                return_value=SimpleNamespace(stdout="{}"),
            ) as run,
        ):
            native.register_tool(self.steam_root, self.tool)
        self.assertEqual(run.call_args.kwargs["user"], account.pw_uid)
        self.assertEqual(run.call_args.kwargs["group"], account.pw_gid)
        self.assertEqual(
            run.call_args.kwargs["extra_groups"],
            os.getgrouplist(account.pw_name, account.pw_gid),
        )
        self.assertIn("-I", run.call_args.args[0])

    def test_foreign_nonroot_user_is_refused(self):
        with (
            patch("armada_compat.native.os.geteuid", return_value=os.geteuid() + 100),
            self.assertRaisesRegex(ValueError, "SEC_OWNER"),
        ):
            native.register_tool(self.steam_root, self.tool)

    def test_invalid_registration_name_is_refused(self):
        for target in [Path("relative"), self.root / "unmanaged-name"]:
            with self.assertRaisesRegex(ValueError, "SEC_PATH"):
                native.register_tool(self.steam_root, target)

    def install_fixture(self):
        archive = self.root / "release.tar.gz"
        definition = b'"compatibilitytools" {"compat_tools" {"original-tool" {"display_name" "Test Proton"}}}'
        with tarfile.open(archive, "w:gz") as bundle:
            for name, body in [
                ("tool/proton", b"#!/bin/sh"),
                ("tool/compatibilitytool.vdf", definition),
            ]:
                member = tarfile.TarInfo(name)
                member.size, member.mode = len(body), 0o755
                bundle.addfile(member, io.BytesIO(body))
        body = archive.read_bytes()
        release = {
            "id": "123",
            "source": "cachyos",
            "tag": "test",
            "name": "proton-arm64.tar.gz",
            "size": len(body),
            "url": "https://github.com/CachyOS/proton-cachyos/releases/download/test/proton-arm64.tar.gz",
            "digest": "sha256:" + hashlib.sha256(body).hexdigest(),
        }
        self.tools.releases = lambda *args: [release]

        class Response(io.BytesIO):
            url = release["url"]

        with patch(
            "urllib.request.urlopen", side_effect=lambda *a, **k: Response(body)
        ):
            return self.tools.install("cachyos", "123", lambda *a: None, lambda: False)

    def test_native_install_registers_and_inventory_deduplicates(self):
        result = self.install_fixture()
        tool = Path(result["path"])
        link = self.steam_root / "compatibilitytools.d" / tool.name
        self.assertEqual(link.resolve(), tool)
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o755)
        self.assertEqual(len(self.tools.inventory()), 1)
        self.assertTrue(self.tools.inventory()[0]["managed"])
        self.assertEqual(self.tools.verify(str(tool))["integrity"], "verified")

    def test_failed_registration_rolls_back_tool_and_receipt(self):
        with (
            patch(
                "armada_compat.tools.register_tool",
                side_effect=ValueError("registration blocked"),
            ),
            self.assertRaisesRegex(ValueError, "registration blocked"),
        ):
            self.install_fixture()
        self.assertEqual(self.tools.ledger(), {})
        self.assertEqual(list(self.target.iterdir()), [])

    def test_readonly_system_tools_remain_visible(self):
        system = self.root / "system/preinstalled"
        system.mkdir(parents=True)
        (system / "compatibilitytool.vdf").write_text(
            '"compatibilitytools" {"compat_tools" {"system-proton" {"display_name" "System"}}}'
        )
        before = (system / "compatibilitytool.vdf").read_bytes()
        items = self.tools.inventory()
        self.assertEqual(len(items), 1)
        self.assertFalse(items[0]["managed"])
        self.assertEqual((system / "compatibilitytool.vdf").read_bytes(), before)
