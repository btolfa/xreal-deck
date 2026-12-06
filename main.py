import asyncio
import json
import os
from collections.abc import Mapping
from contextlib import suppress
from types import MappingProxyType
from typing import Any

from xreal_one import (
    HOST,
    PORT,
    TIMEOUT,
    ConnectionClosed,
    Dimmer,
    Rejected,
    SpatialMode,
    Timeout,
    XrealError,
    XrealOne,
)

import decky

SETTINGS = ("dimmer", "brightness", "stabilizer", "spatial_mode")  # also the order a profile is applied in
BUILTIN_PROFILES: dict[str, dict[str, Any]] = {
    "XRGaming": {"spatial_mode": "follow", "stabilizer": False},
    "Native": {"spatial_mode": "anchor"},
}


def _error(e: XrealError) -> str:
    match e:
        case Rejected():
            return f"rejected by the glasses (status {e.status})"
        case Timeout():
            return "no answer from the glasses"
        case ConnectionClosed():
            return "not connected"
    return str(e)


def _valid(settings: object) -> bool:
    if not isinstance(settings, dict) or not settings or not set(settings) <= set(SETTINGS):
        return False
    checks = {
        "dimmer": lambda v: isinstance(v, str) and v.upper() in Dimmer.__members__,
        "brightness": lambda v: type(v) is int and 0 <= v <= 9,
        "stabilizer": lambda v: type(v) is bool,
        "spatial_mode": lambda v: isinstance(v, str) and v.upper() in SpatialMode.__members__,
    }
    return all(checks[k](v) for k, v in settings.items())


class Plugin:
    host, port, timeout_s = HOST, PORT, TIMEOUT
    client: XrealOne | None = None
    info: Mapping[str, str] = MappingProxyType({})
    # no getter is known for these: the last value the glasses accepted on this connection
    known: Mapping[str, Any] = MappingProxyType({})
    _connect_lock: asyncio.Lock | None = None

    # --- connection ---------------------------------------------------------

    def _closed(self) -> None:
        self.client = None
        self.known = {}
        asyncio.get_running_loop().create_task(decky.emit("connection", False))

    async def _connect(self) -> XrealOne:
        if self._connect_lock is None:
            self._connect_lock = asyncio.Lock()
        async with self._connect_lock:
            if self.client is None or self.client.closed:
                client = await XrealOne.connect(self.host, self.port, timeout_s=self.timeout_s, on_close=self._closed)
                try:
                    self.info = {"version": await client.get_version(), "id": await client.get_id()}
                except XrealError:
                    await client.close()
                    raise
                self.client, self.known = client, {}
            return self.client

    async def get_state(self) -> dict[str, Any]:
        try:
            c = await self._connect()
        except XrealError as e:
            decky.logger.info("not connected: %s", e)
            return {"connected": False}
        state: dict[str, Any] = {"connected": True, **self.info, "brightness": None, "dimmer": None, **self.known}
        try:
            state["spatial_mode"] = (await c.get_spatial_mode()).name.lower()
            state["stabilizer"] = await c.get_stabilizer()
        except XrealError as e:
            state["error"] = _error(e)
        return state

    # --- setters: one request each, no retries -----------------------------

    async def _set(self, setting: str, value: Any) -> dict[str, Any]:
        try:
            c = self.client
            if c is None or c.closed:
                raise ConnectionClosed("not connected")
            match setting:
                case "brightness":
                    await c.set_brightness(value)
                case "dimmer":
                    await c.set_dimmer(Dimmer[value.upper()])
                case "spatial_mode":
                    await c.set_spatial_mode(SpatialMode[value.upper()])
                case "stabilizer":
                    await c.set_stabilizer(value)
        except XrealError as e:
            decky.logger.warning("set %s=%r failed: %s", setting, value, e)
            return {"ok": False, "error": _error(e)}
        if setting in ("brightness", "dimmer"):
            self.known = {**self.known, setting: value}
        return {"ok": True}

    async def set_brightness(self, level: int) -> dict[str, Any]:
        return await self._set("brightness", level)

    async def set_dimmer(self, level: str) -> dict[str, Any]:
        return await self._set("dimmer", level)

    async def set_spatial_mode(self, mode: str) -> dict[str, Any]:
        return await self._set("spatial_mode", mode)

    async def set_stabilizer(self, on: bool) -> dict[str, Any]:
        return await self._set("stabilizer", on)

    # --- profiles -----------------------------------------------------------

    def _profiles_path(self) -> str:
        return os.path.join(decky.DECKY_PLUGIN_SETTINGS_DIR, "profiles.json")

    def _load(self) -> dict[str, dict[str, Any]]:
        """User profiles; raises ValueError on a file that is not ours to overwrite."""
        try:
            with open(self._profiles_path()) as f:
                data = json.load(f)
        except FileNotFoundError:
            return {}
        except (OSError, json.JSONDecodeError) as e:
            raise ValueError(f"profiles.json is unreadable: {e}") from e
        if not isinstance(data, dict) or not all(isinstance(k, str) and _valid(v) for k, v in data.items()):
            raise ValueError("profiles.json has an unexpected format")
        return data

    def _store(self, profiles: dict[str, dict[str, Any]]) -> None:
        path = self._profiles_path()
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(profiles, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)

    async def list_profiles(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "profiles": [{"name": n, "settings": s, "builtin": True} for n, s in BUILTIN_PROFILES.items()]
        }
        try:
            result["profiles"] += [{"name": n, "settings": s, "builtin": False} for n, s in self._load().items()]
        except ValueError as e:
            result["error"] = str(e)
        return result

    async def save_current_profile(self, name: str) -> dict[str, Any]:
        name = name.strip()
        if not name:
            return {"ok": False, "error": "the name is empty"}
        try:
            profiles = self._load()
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        if name in BUILTIN_PROFILES or name in profiles:
            return {"ok": False, "error": f'a profile named "{name}" already exists'}
        state = await self.get_state()
        if not state["connected"] or "error" in state:
            return {"ok": False, "error": state.get("error", "not connected")}
        profiles[name] = {k: state[k] for k in SETTINGS if state.get(k) is not None}
        self._store(profiles)
        return {"ok": True}

    async def delete_profile(self, name: str) -> dict[str, Any]:
        if name in BUILTIN_PROFILES:
            return {"ok": False, "error": "built-in profiles cannot be deleted"}
        try:
            profiles = self._load()
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        if profiles.pop(name, None) is None:
            return {"ok": False, "error": f'no profile named "{name}"'}
        self._store(profiles)
        return {"ok": True}

    async def apply_profile(self, name: str) -> dict[str, Any]:
        try:
            settings = BUILTIN_PROFILES.get(name) or self._load()[name]
        except (KeyError, ValueError) as e:
            return {"applied": [], "failed": None, "error": f"cannot load profile: {e}"}
        applied: list[str] = []
        for setting in SETTINGS:
            if setting not in settings:
                continue
            result = await self._set(setting, settings[setting])
            if not result["ok"]:
                return {"applied": applied, "failed": {"setting": setting, "error": result["error"]}}
            applied.append(setting)
        return {"applied": applied, "failed": None}

    # --- lifecycle ----------------------------------------------------------

    async def _main(self) -> None:
        decky.logger.info("_main started")

    async def _unload(self) -> None:
        if self.client:
            await self.client.close()
        decky.logger.info("unloaded")

    async def _uninstall(self) -> None:
        path = self._profiles_path()
        with suppress(FileNotFoundError):
            os.remove(path)
        decky.logger.info("uninstalled")
