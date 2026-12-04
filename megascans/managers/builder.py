from __future__ import annotations

import dataclasses
import json
import logging

import hou
from component_builder import (
    ArnoldComponentBuilder,
    ComponentBuilder,
    KarmaComponentBuilder,
)

from ..importers import Asset3dImporter, Importer, SurfaceImporter
from .base import AssetType, ImportManager, Options, Renderer

logger = logging.getLogger(__name__)


class BuilderImportManager(ImportManager):
    """An implementation of the ImportManager that uses ComponentBuilders on import."""

    def __init__(self) -> None:
        self.builders: dict[Renderer, ComponentBuilder] = {
            Renderer.ARNOLD: ArnoldComponentBuilder(),
            Renderer.KARMA: KarmaComponentBuilder(),
        }

        self.importers: dict[AssetType, Importer] = {
            AssetType.ASSET_3D: Asset3dImporter(),
            AssetType.SURFACE: SurfaceImporter(),
        }

    def handle_data(self, data: list[dict], options: Options) -> None:
        """Handle the data with the options."""

        try:
            with hou.InterruptableOperation(
                'Importing Megascans assets', open_interrupt_dialog=True
            ) as operation:
                for index, item in enumerate(data):
                    operation.updateProgress(index / len(data))
                    try:
                        with hou.undos.group('Import Asset'):
                            self.import_data(item, options)
                    except Exception as e:
                        hou.undos.performUndo()
                        logger.error('Failed to import data.', exc_info=e)
        except hou.OperationInterrupted:
            logger.info('Import interrupted.')

    def import_data(self, data: dict, options: Options) -> None:
        """Import the data using one of the available Importers."""

        logger.debug(options)
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(json.dumps(data, indent=2))

        data_type = str(data.get('type', ''))
        try:
            importer = self.importers[AssetType(data_type)]
        except (KeyError, ValueError):
            logger.error(f'The asset type {data_type!r} is not supported.')
            return

        builder = self.builders.get(options.renderer)
        if builder is None:
            logger.error(f'The renderer {options.renderer.value!r} is not supported.')
            return

        localize = options.localize
        if localize and hou.hipFile.isNewFile():
            logger.warning('File is not saved. Skipping localizing files.')
            localize = False

        importer.import_data(
            data, builder, dataclasses.replace(options, localize=localize)
        )
