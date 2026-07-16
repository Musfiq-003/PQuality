"""Plugin framework exceptions."""
from __future__ import annotations


class PluginError(Exception):
    """Base plugin error."""


class PluginNotFoundError(PluginError):
    pass


class PluginAlreadyRegisteredError(PluginError):
    pass


class PluginManifestError(PluginError):
    pass


class PluginLoadError(PluginError):
    pass


class PluginIncompatibleError(PluginError):
    pass


class PluginStateError(PluginError):
    pass


class PluginDependencyError(PluginError):
    pass
