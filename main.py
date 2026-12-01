"""Decky API v1 entrypoint. All blocking work runs outside the event loop."""

import asyncio
import logging
import threading
from pathlib import Path

from armada_compat import validation as validate
from armada_compat.common import VERSION, directory_fd
from armada_compat.compatibility import Compatibility
from armada_compat.components import Components
from armada_compat.logs import (
    export_bundle,
    export_history,
    export_summary,
    protect_exports,
)
from armada_compat.memory import Memory
from armada_compat.steam import Steam
from armada_compat.tools import SOURCES, Tools, trusted_release_url

logger = logging.getLogger("armada-compat")


class Plugin:
    def __init__(self):
        self.steam = None
        self.data = Path("/var/lib/armada-compat")
        self.job = {"status": "idle"}
        self.task = None
        self.cancelled = threading.Event()
        self.job_lock = asyncio.Lock()
        self.ready_lock = asyncio.Lock()
        self.ready_task = None
        self.closing = False
        self.memory_task = None
        self.memory_stop = asyncio.Event()

    def _initialize(self):
        if self.steam is None:
            steam = Steam()
            with directory_fd(self.data, create=True, private=True):
                pass
            protect_exports(self.data)
            tools = Tools(steam, self.data)
            memory = Memory(steam, self.data)
            self.components = Components(steam)
            self.tools = tools
            self.memory = memory
            self.steam = steam

    async def ready(self):
        if self.steam is not None:
            return
        async with self.ready_lock:
            if self.steam is not None:
                return
            if self.ready_task is None:
                self.ready_task = asyncio.create_task(
                    asyncio.to_thread(self._initialize)
                )
            try:
                # Cancelling one caller must not release an in-flight initializer to a second thread.
                await asyncio.shield(self.ready_task)
            except Exception:
                self.ready_task = None
                raise

    async def rpc(self, func, *args):
        try:
            await self.ready()
            return {"ok": True, "data": await asyncio.to_thread(func, *args)}
        except Exception as error:  # noqa: BLE001 - Return structured RPC/job failures.
            logger.warning("%s: %s", getattr(func, "__name__", "rpc"), error)
            return {"ok": False, "error": str(error)}

    async def _main(self):
        # Automatic reclaim runs only after the user has enabled its persistent setting.
        try:
            await self.ready()
        except Exception:
            logger.exception("Steam discovery failed; retry on next RPC")
        if not self.closing and self.memory_task is None:
            self.memory_task = asyncio.create_task(self.memory_loop())

    async def memory_loop(self):
        while not self.closing:
            try:
                await self.ready()
                if self.closing:
                    return
                await asyncio.to_thread(self.memory.automatic_tick)
            except Exception:
                logger.exception("Memory policy observation failed")
            try:
                await asyncio.wait_for(self.memory_stop.wait(), 15)
            except TimeoutError:
                pass

    async def _unload(self):
        self.closing = True
        self.cancelled.set()
        self.memory_stop.set()
        if self.ready_task:
            try:
                await asyncio.shield(self.ready_task)
            except Exception:
                logger.exception("Initialization failed during unload")
        if self.steam:
            await asyncio.to_thread(self.memory.stop)
        if self.memory_task:
            try:
                await asyncio.wait_for(asyncio.shield(self.memory_task), 45)
            except TimeoutError:
                logger.warning("Memory worker still finishing a bounded operation")
        if self.task and not self.task.done():
            try:
                await asyncio.wait_for(asyncio.shield(self.task), 45)
            except TimeoutError:
                logger.warning("Worker is still finishing its bounded operation")

    async def get_bootstrap(self):
        def collect():
            return {
                "version": VERSION,
                "build_state": "development",
                "steam_root": str(self.steam.root),
                "libraries": [str(path) for path in self.steam.libraries()],
                "sources": [
                    {
                        "id": key,
                        "name": value["name"],
                        "repo": value["repo"],
                        "description": value.get("description", ""),
                    }
                    for key, value in SOURCES.items()
                ],
                "tools": self.tools.inventory(),
                "games": self.steam.games(),
                "export_directory": str(self.data / "exports"),
                "exports": export_history(self.data),
            }

        return await self.rpc(collect)

    @validate.validate_rpc(source=validate.source_id)
    async def get_releases(self, source, refresh=False):
        return await self.rpc(lambda: self.tools.releases(source, bool(refresh)))

    @validate.validate_rpc(appid=validate.appid)
    async def diagnose_game(self, appid):
        return await self.rpc(lambda: self.steam.diagnostic(appid))

    def compatibility(self):
        return Compatibility(self.steam, self.data)

    @validate.validate_rpc(appid=validate.appid)
    async def get_game_compatibility(self, appid):
        return await self.rpc(lambda: self.compatibility().snapshot(appid))

    @validate.validate_rpc(appid=validate.appid)
    async def set_game_compatibility(
        self, appid, patch, revision, steam_before, steam_after
    ):
        return await self.rpc(
            lambda: self.compatibility().apply(
                appid, patch, revision, steam_before, steam_after
            )
        )

    @validate.validate_rpc(appid=validate.appid)
    async def restore_game_compatibility(self, appid, steam_current):
        return await self.rpc(
            lambda: self.compatibility().restore(appid, steam_current)
        )

    @validate.validate_rpc(appid=validate.appid)
    async def finish_game_restore(self, appid, token):
        return await self.rpc(lambda: self.compatibility().finish_restore(appid, token))

    @validate.validate_rpc(appid=validate.appid)
    async def get_game_components(self, appid):
        return await self.rpc(lambda: self.components.invoke("snapshot", appid))

    @validate.validate_rpc(url=trusted_release_url)
    async def get_mirror_status(self, url, refresh=False):
        return await self.rpc(lambda: self.tools.mirror_status(url, bool(refresh)))

    async def get_memory(self):
        return await self.rpc(lambda: self.memory.snapshot())

    async def set_memory_enabled(self, enabled):
        return await self.rpc(lambda: self.memory.set_enabled(enabled))

    async def set_memory_auto_enabled(self, enabled):
        return await self.rpc(lambda: self.memory.set_auto_enabled(enabled))

    async def reclaim_memory(self):
        return await self.rpc(lambda: self.memory.reclaim())

    async def get_export_summary(self, name):
        return await self.rpc(lambda: export_summary(self.data, name))

    async def get_job(self):
        return {"ok": True, "data": dict(self.job)}

    async def cancel_job(self):
        self.cancelled.set()
        return {"ok": True, "data": {"requested": True}}

    @validate.validate_rpc(
        check=validate.job_parameters,
        kind=validate.job_kind,
        source=validate.optional(validate.source_id),
        asset_id=validate.optional(validate.asset_id),
        tool_id=validate.optional(validate.tool_id),
        appid=validate.optional(validate.appid),
        download_route=validate.download_route,
        component_id=validate.optional(validate.component_id),
        export_mode=validate.export_mode,
    )
    async def start_job(
        self,
        kind,
        source="",
        asset_id="",
        tool_id="",
        appid="",
        download_route="",
        component_id="",
        export_mode="minimal",
    ):
        async with self.job_lock:
            if self.closing:
                return {"ok": False, "error": "插件正在卸载"}
            if self.task and not self.task.done():
                return {"ok": False, "error": "已有任务正在运行"}
            try:
                await self.ready()
                if kind in ("verify", "repair"):
                    inventory = await asyncio.to_thread(self.tools.inventory)
                    if not any(item["id"] == tool_id for item in inventory):
                        raise ValueError("工具 ID 不在已发现的工具列表中")
            except Exception as error:  # noqa: BLE001 - Return structured RPC/job failures.
                return {"ok": False, "error": str(error)}
            component_actions = validate.COMPONENT_ACTIONS
            self.cancelled.clear()
            context = {
                "kind": kind,
                "tool_id": tool_id if kind in ["verify", "repair"] else "",
            }
            if kind in component_actions:
                context.update(appid=str(appid), component_id=component_id)
            self.job = {
                "status": "running",
                **context,
                "phase": "starting",
                "done": 0,
                "total": 0,
            }

            def progress(phase, done, total, route=""):
                self.job = {
                    "status": "running",
                    **context,
                    "route": route,
                    "phase": phase,
                    "done": done,
                    "total": total,
                }

            def work():
                if kind in component_actions:
                    return self.components.invoke(
                        component_actions[kind],
                        appid,
                        component_id,
                        progress,
                        self.cancelled.is_set,
                    )
                if kind == "install":
                    return self.tools.install(
                        source,
                        asset_id,
                        progress,
                        self.cancelled.is_set,
                        download_route,
                    )
                if kind == "verify":
                    return self.tools.verify(tool_id)
                if kind == "repair":
                    return self.tools.repair_permissions(tool_id)
                return export_bundle(
                    self.steam,
                    self.memory,
                    self.tools,
                    self.data,
                    appid,
                    minimal=export_mode == "minimal",
                )

            async def run():
                try:
                    data = await asyncio.to_thread(work)
                    self.job = {"status": "done", **context, "result": data}
                except Exception as error:  # noqa: BLE001 - Return structured RPC/job failures.
                    logger.warning("Job %s failed: %s", kind, error)
                    self.job = {"status": "error", **context, "error": str(error)}

            self.task = asyncio.create_task(run())
            return {"ok": True, "data": dict(self.job)}
