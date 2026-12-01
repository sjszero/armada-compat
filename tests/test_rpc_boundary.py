"""Exercise concurrency and the root RPC boundary without production state."""

import asyncio
import threading
from types import SimpleNamespace
from unittest.mock import Mock, patch

from armada_compat.tools import SOURCES, trusted_release_url
from test_core import Fixture

from main import Plugin


async def entered(event):
    async def poll():
        while not event.is_set():
            await asyncio.sleep(0.001)

    await asyncio.wait_for(poll(), 0.5)


class InitializationTests(Fixture):
    def test_parallel_first_rpcs_leave_loop_responsive_and_construct_once(self):
        async def run():
            plugin = Plugin()
            plugin.data = self.data
            started, release = threading.Event(), threading.Event()
            loop_thread = threading.get_ident()
            worker_threads = []

            def discover():
                worker_threads.append(threading.get_ident())
                started.set()
                if not release.wait(2):
                    raise RuntimeError("initialization blocked event loop")
                return self.steam

            memory = SimpleNamespace(snapshot=lambda: {"fixture": True})
            with (
                patch("main.Steam", side_effect=discover) as constructor,
                patch("main.Memory", return_value=memory),
            ):
                calls = [asyncio.create_task(plugin.get_memory()) for _ in range(12)]
                try:
                    await entered(started)
                    # This continuation runs while Steam discovery is still blocked.
                    self.assertTrue(all(not call.done() for call in calls))
                    self.assertEqual(constructor.call_count, 1)
                    self.assertNotEqual(worker_threads[0], loop_thread)
                finally:
                    release.set()
                results = await asyncio.gather(*calls)
                self.assertTrue(
                    all(
                        result == {"ok": True, "data": {"fixture": True}}
                        for result in results
                    )
                )
                self.assertEqual(constructor.call_count, 1)

        asyncio.run(run())

    def test_cancelled_waiter_cannot_start_second_initializer(self):
        async def run():
            plugin = Plugin()
            started, release = threading.Event(), threading.Event()

            def initialize():
                started.set()
                if not release.wait(2):
                    raise RuntimeError("test release timed out")
                plugin.steam = self.steam

            with patch.object(
                plugin, "_initialize", side_effect=initialize
            ) as constructor:
                first = asyncio.create_task(plugin.ready())
                try:
                    await entered(started)
                    first.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await first
                    second = asyncio.create_task(plugin.ready())
                    await asyncio.sleep(0)
                    self.assertFalse(second.done())
                    self.assertEqual(constructor.call_count, 1)
                finally:
                    release.set()
                await second
                self.assertIs(plugin.steam, self.steam)
                self.assertEqual(constructor.call_count, 1)

        asyncio.run(run())

    def test_failed_initialization_is_not_published_and_can_retry(self):
        async def run():
            plugin = Plugin()
            plugin.data = self.data
            with patch(
                "main.Steam", side_effect=[RuntimeError("fixture missing"), self.steam]
            ) as constructor:
                first = await plugin.rpc(lambda: "ready")
                self.assertEqual(first, {"ok": False, "error": "fixture missing"})
                self.assertIsNone(plugin.steam)
                second = await plugin.rpc(lambda: str(plugin.steam.root))
                self.assertTrue(second["ok"])
                self.assertEqual(constructor.call_count, 2)

        asyncio.run(run())

    def test_unload_drains_existing_initializer_before_stopping_memory(self):
        async def run():
            plugin = Plugin()
            started, release = threading.Event(), threading.Event()
            stop = Mock()

            def initialize():
                started.set()
                if not release.wait(2):
                    raise RuntimeError("test release timed out")
                plugin.memory = SimpleNamespace(stop=stop)
                plugin.steam = self.steam

            with patch.object(plugin, "_initialize", side_effect=initialize):
                first = asyncio.create_task(plugin.ready())
                try:
                    await entered(started)
                    unload = asyncio.create_task(plugin._unload())
                    await asyncio.sleep(0)
                    self.assertFalse(unload.done())
                    stop.assert_not_called()
                finally:
                    release.set()
                await asyncio.gather(first, unload)
                stop.assert_called_once()

        asyncio.run(run())


class BoundaryTests(Fixture):
    def test_bad_jobs_rejected_before_discovery_network_and_state_changes(self):
        cases = [
            {"kind": "shell"},
            {"kind": []},
            {"kind": "install"},
            {"kind": "install", "source": "cachyos"},
            {"kind": "install", "source": "https://evil.invalid", "asset_id": "12"},
            {"kind": "install", "source": [], "asset_id": "12"},
            *[
                {"kind": "install", "source": "cachyos", "asset_id": value}
                for value in (
                    "../12",
                    "0",
                    "01",
                    -1,
                    True,
                    None,
                    [],
                    {},
                    "18446744073709551616",
                )
            ],
            {
                "kind": "install",
                "source": "cachyos",
                "asset_id": "12",
                "download_route": "https://evil.invalid",
            },
            {"kind": "verify"},
            {"kind": "repair", "tool_id": "../tool"},
            {"kind": "verify", "tool_id": "/tmp/../tool"},
            {"kind": "verify", "tool_id": "/tmp/tool\x00"},
            *[
                {"kind": "export", "appid": value}
                for value in ("../42", "0", "4294967296", True, None, {}, 42.0)
            ],
            {"kind": "export", "export_mode": "unknown"},
            {"kind": "component-install", "appid": "42"},
            {"kind": "component-install", "component_id": "xinput"},
            {"kind": "component-remove", "appid": "42", "component_id": "../xinput"},
            {"kind": "component-verify", "appid": "42", "component_id": []},
        ]

        async def run():
            with (
                patch("main.Steam") as discovery,
                patch("urllib.request.urlopen") as network,
            ):
                for arguments in cases:
                    with self.subTest(arguments=arguments):
                        plugin = Plugin()
                        plugin.cancelled.set()
                        result = await plugin.start_job(**arguments)
                        self.assertFalse(result["ok"], arguments)
                        self.assertIsNone(plugin.task)
                        self.assertIsNone(plugin.ready_task)
                        self.assertEqual(plugin.job, {"status": "idle"})
                        self.assertTrue(plugin.cancelled.is_set())
                discovery.assert_not_called()
                network.assert_not_called()

        asyncio.run(run())

    def test_all_game_rpcs_reject_invalid_appids_before_discovery(self):
        methods = {
            "diagnose_game": {},
            "get_game_recovery": {},
            "restore_game_compatibility": {"steam_current": {}},
            "finish_game_restore": {"token": ""},
            "get_game_components": {},
        }

        async def run():
            plugin = Plugin()
            with patch("main.Steam") as discovery:
                for name, arguments in methods.items():
                    for bad in ("../42", [], True, None, "4294967296"):
                        with self.subTest(method=name, appid=bad):
                            result = await getattr(plugin, name)(appid=bad, **arguments)
                            self.assertFalse(result["ok"])
                self.assertFalse((await plugin.diagnose_game())["ok"])
                self.assertFalse((await plugin.get_releases({}))["ok"])
                discovery.assert_not_called()

        asyncio.run(run())

    def test_valid_integer_appid_is_normalized_and_reaches_existing_backend(self):
        async def run():
            plugin = Plugin()
            plugin.steam = self.steam
            with patch.object(
                self.steam, "diagnostic", return_value={"fixture": True}
            ) as diagnostic:
                self.assertTrue((await plugin.diagnose_game(appid=4294967295))["ok"])
                diagnostic.assert_called_once_with("4294967295")

        asyncio.run(run())

    def test_unknown_inventory_id_rejected_without_creating_job(self):
        async def run():
            plugin = Plugin()
            plugin.steam = self.steam
            plugin.tools = SimpleNamespace(inventory=list)
            plugin.cancelled.set()
            result = await plugin.start_job("repair", tool_id="/tmp/unknown-tool")
            self.assertFalse(result["ok"])
            self.assertIn("工具列表", result["error"])
            self.assertIsNone(plugin.task)
            self.assertEqual(plugin.job, {"status": "idle"})
            self.assertTrue(plugin.cancelled.is_set())

        asyncio.run(run())

    def test_mirror_urls_fail_closed_before_discovery_or_network(self):
        prefix = "https://github.com/CachyOS/proton-cachyos/releases/download/"
        bad = [
            None,
            [],
            "http://127.0.0.1/",
            "https://evil.invalid/release",
            prefix,
            prefix + "tag/file?redirect=evil",
            prefix + "tag/file#fragment",
            prefix + "../file",
            prefix + "tag/%2e%2e/file",
            prefix + "tag\\file",
            prefix + "tag/file\n",
            prefix + "tag/file\x7f",
        ]

        async def run():
            plugin = Plugin()
            with (
                patch("main.Steam") as discovery,
                patch("urllib.request.urlopen") as network,
            ):
                for url in bad:
                    with self.subTest(url=url):
                        self.assertFalse((await plugin.get_mirror_status(url))["ok"])
                        with self.assertRaises((ValueError, TypeError)):
                            self.tools.download_routes(url)
                discovery.assert_not_called()
                network.assert_not_called()

        asyncio.run(run())

    def test_store_sources_refused_before_initialization_or_network(self):
        async def run():
            plugin = Plugin()
            with patch('main.Steam') as discovery, patch('urllib.request.urlopen') as network:
                for source, repo in [('droiddeck', 'Droid-Deck/DroidDeck-Proton'), ('geproton', 'GloriousEggroll/proton-ge-custom')]:
                    for result in [await plugin.get_releases(source), await plugin.start_job('install', source=source, asset_id='123')]:
                        self.assertFalse(result['ok'])
                        self.assertIn('Armada Store', result['error'])
                    with self.assertRaises(ValueError):
                        trusted_release_url(f'https://github.com/{repo}/releases/download/v1/tool-aarch64.tar.gz')
                    with self.assertRaises(ValueError):
                        self.tools.install(source, '123', lambda *args: None, lambda: False)
                self.assertFalse(hasattr(plugin, 'set_game_compatibility'))
                self.assertFalse(hasattr(plugin, 'get_game_compatibility'))
                self.assertIsNone(plugin.task)
                self.assertFalse(self.data.exists())
                discovery.assert_not_called()
                network.assert_not_called()
        asyncio.run(run())

    def test_all_catalog_release_urls_remain_allowed(self):
        for spec in SOURCES.values():
            url = f"https://github.com/{spec['repo']}/releases/download/v1%2Ftest/tool-arm64.tar.gz"
            self.assertEqual(trusted_release_url(url), url)
