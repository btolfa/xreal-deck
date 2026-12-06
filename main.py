import decky


class Plugin:
    async def _main(self) -> None:
        decky.logger.info("_main started")

    async def _unload(self) -> None:
        decky.logger.info("unloaded")

    async def _uninstall(self) -> None:
        decky.logger.info("uninstalled")
