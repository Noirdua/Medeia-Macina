"""Session-scoped active plugin/instance memory.

Commands remember the last explicit ``-plugin`` / ``-instance`` values. Later
commands that declare those flags can omit them and reuse the remembered values
until a new value is supplied. This is REPL session state: it is never written
to config and resets with the process.
"""

from __future__ import annotations

from typing import Optional

_plugin: Optional[str] = None
_instance: Optional[str] = None


def _clean(value: object) -> Optional[str]:
    text = str(value or "").strip()
    return text or None


def get_active_plugin() -> Optional[str]:
    return _plugin


def get_active_instance() -> Optional[str]:
    return _instance


def set_active_plugin(value: object) -> None:
    global _plugin
    _plugin = _clean(value)


def set_active_instance(value: object) -> None:
    global _instance
    _instance = _clean(value)


def clear_active() -> None:
    global _plugin, _instance
    _plugin = None
    _instance = None


def remember_explicit(plugin: object = None, instance: object = None) -> None:
    """Store values the user actually passed. Does not fill missing ones."""

    global _plugin, _instance

    plugin_text = _clean(plugin)
    instance_text = _clean(instance)
    if plugin_text:
        if _plugin and _plugin.lower() != plugin_text.lower() and not instance_text:
            _instance = None
        _plugin = plugin_text
    if instance_text:
        _instance = instance_text


def instance_for_plugin(plugin: object) -> Optional[str]:
    plugin_text = _clean(plugin)
    if not plugin_text or not _instance or not _plugin:
        return None
    if _plugin.lower() != plugin_text.lower():
        return None
    return _instance


def resolve_search_target(
    plugin: object,
    flag_instance: object = None,
    query_instance: object = None,
) -> tuple[Optional[str], Optional[str]]:
    """Resolve a search target and update memory.

    ``-instance`` without ``-plugin`` stays a storage-backend search.
    A query ``instance:`` is an explicit instance for the active plugin.
    """

    plugin_text = _clean(plugin)
    flag_text = _clean(flag_instance)
    query_text = _clean(query_instance)

    if flag_text and not plugin_text and not query_text:
        remember_explicit(instance=flag_text)
        return None, flag_text

    explicit_instance = flag_text or query_text
    if not plugin_text:
        plugin_text = _plugin
    if plugin_text and not explicit_instance:
        explicit_instance = instance_for_plugin(plugin_text)
    if plugin_text or explicit_instance:
        remember_explicit(plugin_text, explicit_instance)
    return plugin_text, explicit_instance
