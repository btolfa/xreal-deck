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

# also the order a profile is applied in: UltraWide goes after spatial mode, which leaves UltraWide for Follow
SETTINGS = ("dimmer", "brightness", "colour_temp", "stabilizer", "spatial_mode", "ultrawide")
FORMAT_SLOTS = {"21:9": 3, "16:18": 7, "32:9": 2}  # 0x286B slots seen in the glasses' menu (docs/protocol.md)
ULTRAWIDE = ("off", *FORMAT_SLOTS)
SLEEP_TIMERS = ("30 s", "5 min", "10 min", "20 min", "1 h", "never")  # sleep level 0-5, from the glasses' menu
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


def _named(table: Mapping[str, int], value: int, what: str) -> str:
    """The name the spike recorded for a raw value; an unknown value is an error, not a guess."""
    for name, raw in table.items():
        if raw == value:
            return name
    raise XrealError(f"unknown {what} {value}")


def _valid(settings: object) -> bool:
    if not isinstance(settings, dict) or not settings or not set(settings) <= set(SETTINGS):
        return False
    checks = {
        "dimmer": lambda v: isinstance(v, str) and v.upper() in Dimmer.__members__,
        "brightness": lambda v: type(v) is int and 0 <= v <= 9,
        "colour_temp": lambda v: type(v) is int and 0 <= v <= 8,
        "stabilizer": lambda v: type(v) is bool,
        "spatial_mode": lambda v: isinstance(v, str) and v.upper() in SpatialMode.__members__,
        "ultrawide": lambda v: v in ULTRAWIDE,
    }
    # UltraWide works only in Anchor
    if settings.get("ultrawide", "off") != "off" and str(settings.get("spatial_mode", "anchor")).upper() != "ANCHOR":
        return False
    return all(checks[k](v) for k, v in settings.items())


class Plugin:
    host, port, timeout_s = HOST, PORT, TIMEOUT
    client: XrealOne | None = None
    info: Mapping[str, str] = MappingProxyType({})
    _connect_lock: asyncio.Lock | None = None
    _set_lock: asyncio.Lock | None = None

    # --- connection ---------------------------------------------------------

    def _closed(self) -> None:
        self.client = None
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
                self.client = client
            return self.client

    def _sets(self) -> asyncio.Lock:
        if self._set_lock is None:
            self._set_lock = asyncio.Lock()
        return self._set_lock

    async def get_state(self) -> dict[str, Any]:
        try:
            c = await self._connect()
        except XrealError as e:
            decky.logger.info("not connected: %s", e)
            return {"connected": False}
        state: dict[str, Any] = {"connected": True, **self.info}
        # waits for a set in progress: a panel remounted mid-set (a dropdown closing) would read a half-applied change
        async with self._sets():
            try:
                state["brightness"] = await c.get_brightness()
                state["dimmer"] = (await c.get_dimmer()).name.lower()
                state["spatial_mode"] = (await c.get_spatial_mode()).name.lower()
                # outside UltraWide 0x286A reads 1, which is not a format
                state["ultrawide"] = (
                    _named(FORMAT_SLOTS, await c.get_aspect_ratio(), "UltraWide format slot")
                    if await c.get_ultrawide()
                    else "off"
                )
                state["stabilizer"] = await c.get_stabilizer()
                colour_temp = await c.get_colour_temp()
                if colour_temp not in range(9):
                    raise XrealError(f"unknown colour temperature level {colour_temp}")
                state["colour_temp"] = colour_temp
                state["wear_detection"] = await c.get_wear_detection()
                levels = {name: level for level, name in enumerate(SLEEP_TIMERS)}
                state["sleep_timer"] = _named(levels, await c.get_sleep_level(), "sleep level")
            except XrealError as e:
                state["error"] = _error(e)
        return state

    # --- setters: no retries here; xreal_one resends display setters while the glasses answer busy (5001) ---

    async def _set(self, setting: str, value: Any) -> dict[str, Any]:
        # One set at a time, in call order: concurrent sets (a dragged slider) end on a wrong value on the glasses.
        async with self._sets():
            return await self._set_one(setting, value)

    async def _set_one(self, setting: str, value: Any) -> dict[str, Any]:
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
                    mode = SpatialMode[value.upper()]
                    in_ultrawide = await c.get_ultrawide()
                    # UltraWide is Anchor already; Follow and Side View need it off first (0x2826 = 0 lands in Anchor)
                    if not (in_ultrawide and mode is SpatialMode.ANCHOR):
                        if in_ultrawide:
                            await c.set_ultrawide(False)
                        await c.set_spatial_mode(mode)
                case "ultrawide" if value == "off":
                    if await c.get_ultrawide():
                        await c.set_ultrawide(False)
                case "ultrawide":
                    # 0x286B enters UltraWide in that format, or switches it; 0x2826 = 1 would reset the format
                    await c.set_aspect_ratio(FORMAT_SLOTS[value])
                case "stabilizer":
                    await c.set_stabilizer(value)
                case "colour_temp":
                    await c.set_colour_temp(value)
                case "wear_detection":
                    await c.set_wear_detection(value)
                case "sleep_timer":
                    await c.set_sleep_level(SLEEP_TIMERS.index(value))
                case "recenter":
                    await c.recenter()
        except XrealError as e:
            decky.logger.warning("set %s=%r failed: %s", setting, value, e)
            return {"ok": False, "error": _error(e)}
        return {"ok": True}

    async def set_brightness(self, level: int) -> dict[str, Any]:
        return await self._set("brightness", level)

    async def set_dimmer(self, level: str) -> dict[str, Any]:
        return await self._set("dimmer", level)

    async def set_spatial_mode(self, mode: str) -> dict[str, Any]:
        return await self._set("spatial_mode", mode)

    async def set_stabilizer(self, on: bool) -> dict[str, Any]:
        return await self._set("stabilizer", on)

    async def set_colour_temp(self, level: int) -> dict[str, Any]:
        return await self._set("colour_temp", level)

    async def set_ultrawide(self, value: str) -> dict[str, Any]:
        return await self._set("ultrawide", value)

    async def set_wear_detection(self, on: bool) -> dict[str, Any]:
        return await self._set("wear_detection", on)

    async def set_sleep_timer(self, duration: str) -> dict[str, Any]:
        return await self._set("sleep_timer", duration)

    async def recenter(self) -> dict[str, Any]:
        return await self._set("recenter", None)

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

    async def save_current_profile(self, name: str, overwrite: bool = False) -> dict[str, Any]:
        name = name.strip()
        if not name:
            return {"ok": False, "error": "the name is empty"}
        try:
            profiles = self._load()
        except ValueError as e:
            return {"ok": False, "error": str(e)}
        if name in BUILTIN_PROFILES or (name in profiles and not overwrite):
            return {"ok": False, "error": f'a profile named "{name}" already exists'}
        if overwrite and name not in profiles:
            return {"ok": False, "error": f'no profile named "{name}"'}
        state = await self.get_state()
        if not state["connected"] or "error" in state:
            return {"ok": False, "error": state.get("error", "not connected")}
        profiles[name] = {k: state[k] for k in SETTINGS}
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
