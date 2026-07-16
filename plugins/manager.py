"""PluginManager: install/enable/disable/update/reload with dependency ordering."""
from __future__ import annotations

import logging
from typing import Any

from plugins.api import Plugin, PluginContext, PluginState
from plugins.discovery import DiscoveredPlugin, discover_all
from plugins.errors import (
    PluginDependencyError,
    PluginNotFoundError,
    PluginStateError,
)
from plugins.loader import instantiate_plugin, reload_plugin_module
from plugins.manifest import PluginManifest
from plugins.registry_v2 import PluginRecord, PluginRegistry

logger = logging.getLogger(__name__)


class PluginManager:
    """Production plugin lifecycle manager."""

    def __init__(
        self,
        *,
        registry: PluginRegistry | None = None,
        services: dict[str, Any] | None = None,
    ) -> None:
        self.registry = registry or PluginRegistry()
        self._services = services or {}

    # -- Discovery + install ----------------------------------------------

    def install_discovered(
        self, plugins: list[DiscoveredPlugin], *, auto_enable: bool = False
    ) -> list[PluginRecord]:
        installed: list[PluginRecord] = []
        for dp in plugins:
            if self.registry.contains(dp.manifest.name):
                continue
            installed.append(self._install(dp.manifest, source=dp.source))
        if auto_enable:
            for name in self._resolve_order([p.manifest.name for p in installed]):
                try:
                    self.enable(name)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("auto-enable failed: %s (%s)", name, exc)
        return installed

    def discover_and_install(
        self,
        directories: list[str] | None = None,
        *,
        auto_enable: bool = False,
    ) -> list[PluginRecord]:
        return self.install_discovered(
            discover_all(directories), auto_enable=auto_enable
        )

    def install(self, manifest: PluginManifest, *, source: str = "manual") -> PluginRecord:
        return self._install(manifest, source=source)

    def uninstall(self, name: str) -> None:
        rec = self.registry.get(name)
        if rec.state is PluginState.ENABLED:
            self.disable(name)
        self.registry.remove(name)

    # -- Lifecycle ---------------------------------------------------------

    def enable(self, name: str) -> PluginRecord:
        rec = self.registry.get(name)
        if rec.state is PluginState.ENABLED:
            return rec
        self._check_dependencies(rec.manifest)
        try:
            if rec.instance is None:
                rec.instance = instantiate_plugin(rec.manifest)
                rec.instance.context = rec.context
                self._sync_run(rec.instance.on_load())
            self._sync_run(rec.instance.on_enable())
            rec.state = PluginState.ENABLED
            rec.last_error = None
        except Exception as exc:  # noqa: BLE001
            rec.state = PluginState.ERROR
            rec.last_error = str(exc)
            raise
        return rec

    def disable(self, name: str) -> PluginRecord:
        rec = self.registry.get(name)
        if rec.state is not PluginState.ENABLED:
            return rec
        if rec.instance is not None:
            self._sync_run(rec.instance.on_disable())
        rec.state = PluginState.DISABLED
        return rec

    def unload(self, name: str) -> PluginRecord:
        rec = self.registry.get(name)
        if rec.state is PluginState.ENABLED:
            self.disable(name)
        if rec.instance is not None:
            self._sync_run(rec.instance.on_unload())
            rec.instance = None
        rec.state = PluginState.UNLOADED
        return rec

    # -- Config, update, hot reload ---------------------------------------

    def update_config(self, name: str, new_config: dict[str, Any]) -> PluginRecord:
        rec = self.registry.get(name)
        rec.context.config = {**rec.manifest.default_config, **new_config}
        if rec.instance is not None:
            self._sync_run(rec.instance.on_config_change(rec.context.config))
        return rec

    def update(self, name: str, new_manifest: PluginManifest) -> PluginRecord:
        """Swap in a new manifest version and reload the plugin in place."""
        rec = self.registry.get(name)
        if new_manifest.name != name:
            raise PluginStateError(
                f"update manifest name mismatch: {new_manifest.name} != {name}"
            )
        was_enabled = rec.state is PluginState.ENABLED
        self.unload(name)
        rec.manifest = new_manifest
        rec.context = PluginContext(
            manifest=new_manifest,
            config={**new_manifest.default_config, **rec.context.config},
            services=self._services,
        )
        self.registry.replace(rec)
        if was_enabled:
            self.enable(name)
        return rec

    def reload(self, name: str) -> PluginRecord:
        """Hot reload: reimport the plugin's module and rebuild the instance."""
        rec = self.registry.get(name)
        was_enabled = rec.state is PluginState.ENABLED
        if was_enabled:
            self.disable(name)
        if rec.instance is not None:
            self._sync_run(rec.instance.on_unload())
            rec.instance = None
        reload_plugin_module(rec.manifest)
        if was_enabled:
            self.enable(name)
        return rec

    # -- Internals ---------------------------------------------------------

    def _install(self, manifest: PluginManifest, *, source: str) -> PluginRecord:
        context = PluginContext(
            manifest=manifest,
            config=dict(manifest.default_config),
            services=self._services,
        )
        record = PluginRecord(
            manifest=manifest,
            context=context,
            instance=None,
            state=PluginState.INSTALLED,
            source=source,
        )
        self.registry.add(record)
        return record

    def _check_dependencies(self, manifest: PluginManifest) -> None:
        for dep in manifest.requires:
            try:
                dep_rec = self.registry.get(dep)
            except PluginNotFoundError as e:
                raise PluginDependencyError(
                    f"plugin {manifest.name} requires missing plugin {dep!r}"
                ) from e
            if dep_rec.state is not PluginState.ENABLED:
                raise PluginDependencyError(
                    f"plugin {manifest.name} requires {dep!r} to be enabled "
                    f"(currently {dep_rec.state.value})"
                )

    def _resolve_order(self, names: list[str]) -> list[str]:
        """Topologically sort by declared `requires` (missing deps ignored here)."""
        remaining = set(names)
        ordered: list[str] = []
        while remaining:
            progress = False
            for name in sorted(remaining):
                try:
                    deps = set(self.registry.get(name).manifest.requires)
                except PluginNotFoundError:
                    continue
                unmet = deps & remaining
                if not unmet:
                    ordered.append(name)
                    remaining.remove(name)
                    progress = True
            if not progress:
                # cycle or missing dep; append remaining in stable order
                ordered.extend(sorted(remaining))
                break
        return ordered

    @staticmethod
    def _sync_run(coro) -> None:
        """Run a coroutine returned by a lifecycle hook, supporting sync/async."""
        if coro is None:
            return
        import asyncio
        import inspect

        if not inspect.iscoroutine(coro):
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            asyncio.run(coro)
            return
        # Inside a running loop: schedule and wait.
        loop.run_until_complete(coro)  # pragma: no cover
