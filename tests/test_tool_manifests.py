"""Steam tool manifests cover Proton, Linux translation and Android tools."""
import json
from unittest.mock import patch

from test_core import Fixture
from armada_compat.tools import launcher_findings


class ToolManifests(Fixture):
    def tool(self, launcher, command=None):
        root = self.tools.target / 'external'
        root.mkdir(parents=True, exist_ok=True)
        (root / 'compatibilitytool.vdf').write_text(
            '"compatibilitytools" {"compat_tools" {"external" {"display_name" "External"}}}')
        if command is not None:
            (root / 'toolmanifest.vdf').write_text(
                '"manifest" {"commandline" ' + json.dumps(command) + '}')
        if launcher is not None:
            path = root / launcher
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('#!/bin/sh\nexit 99\n')
            path.chmod(0o755)
        return root

    def test_upstream_launchers_do_not_require_proton(self):
        for launcher in ('proton', 'fex-compat-tool', 'lepton', 'box64-run'):
            with self.subTest(launcher=launcher):
                root = self.tool(launcher, '/' + launcher + ' %verb% --')
                result = self.tools.verify(str(root))
                self.assertEqual(result['findings'], [])
                self.assertEqual(result['integrity'], 'unavailable')
                self.assertIsNone(result['ok'])

    def test_missing_actual_launcher_is_reported(self):
        root = self.tool('proton', '/lepton %verb% --')
        self.assertIn('lepton: missing launcher', self.tools.verify(str(root))['findings'])

    def test_non_executable_launcher_is_reported(self):
        root = self.tool('lepton', '/lepton %verb% --')
        (root / 'lepton').chmod(0o644)
        self.assertEqual(launcher_findings(root), ['lepton: launcher is not executable'])

    def test_command_is_only_inspected(self):
        root = self.tool('lepton', '/lepton %verb% --')
        with patch('subprocess.run') as execute, patch('os.execve') as execve:
            self.assertEqual(launcher_findings(root), [])
        execute.assert_not_called()
        execve.assert_not_called()

    def test_quoted_path_with_spaces(self):
        root = self.tool('bin/my launcher', '"/bin/my launcher" %verb%')
        self.assertEqual(launcher_findings(root), [])

    def test_legacy_proton_without_manifest(self):
        root = self.tool('proton')
        self.assertEqual(launcher_findings(root), [])

    def test_missing_manifest_is_not_a_proton_error(self):
        root = self.tool('lepton')
        self.assertEqual(launcher_findings(root), ['toolmanifest.vdf: missing launcher manifest'])

    def test_invalid_and_traversing_commands(self):
        for command in ('', ' ', '"', '/../outside %verb%', '//outside %verb%', '%WRAPPER% %verb%'):
            with self.subTest(command=command):
                root = self.tool(None, command)
                self.assertTrue(launcher_findings(root))

    def test_invalid_manifest_shape(self):
        root = self.tool('proton', '/proton %verb%')
        (root / 'toolmanifest.vdf').write_text('"manifest" "invalid"')
        self.assertTrue(launcher_findings(root))
