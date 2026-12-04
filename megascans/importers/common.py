from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Sequence

import hou
from component_builder import (
    ComponentType,
    Geometry,
    Material,
    PolyReduceProxy,
    TextureMap,
)

logger = logging.getLogger(__name__)

MEGASCANS_TO_METERS = 0.01
PROXY_PERCENTAGE = 5
LOCALIZE_DESTINATION = '$HIP/source'

CHANNELS = {
    'albedo': ComponentType.BASE_COLOR,
    'metalness': ComponentType.METALNESS,
    'roughness': ComponentType.SPECULAR_ROUGHNESS,
    'transmission': ComponentType.TRANSMISSION_COLOR,
    'translucency': ComponentType.SUBSURFACE_COLOR,
    'emission': ComponentType.EMISSION_COLOR,
    'opacity': ComponentType.OPACITY,
    'normal': ComponentType.NORMAL,
    'displacement': ComponentType.DISPLACEMENT,
}


def get_material(
    data: dict, localize: bool = False, triplanar: bool = False
) -> Material:
    """Return the Material options from a data dictionary."""

    name = data['id']

    # Textures
    textures: dict[ComponentType, TextureMap] = {}
    for component in data['components']:
        path = component['path']
        component_type = component['type']

        channel = CHANNELS.get(component_type)
        if channel is None:
            logger.warning(f'Could not map {component_type!r} to a channel.')
            continue

        if localize:
            path = localize_file(path)

        texture = TextureMap(path=path)
        textures[channel] = texture

    # Material
    return Material(name=name, textures=textures, triplanar=triplanar)


def get_geometry(data: dict, localize: bool = False, proxy: bool = False) -> Geometry:
    """Return the Geometry options from a data dictionary."""

    mesh_list = data['meshList']
    if mesh_list:
        mesh = mesh_list[0]
        path = mesh['path']
        if localize:
            path = localize_file(path)
    else:
        path = ''
    geometry_proxy = PolyReduceProxy(percentage=PROXY_PERCENTAGE) if proxy else None
    return Geometry(path=path, scale=MEGASCANS_TO_METERS, proxy=geometry_proxy)


def get_current_node() -> hou.Node | None:
    """Return the Node of the active NetworkEditor."""

    current_pane = hou.ui.paneTabOfType(hou.paneTabType.NetworkEditor)
    if isinstance(current_pane, hou.NetworkEditor):
        return current_pane.pwd()
    return None


def get_bounding_box(nodes: Sequence[hou.NetworkMovableItem]) -> hou.BoundingRect:
    """Return the BoundingRect for Nodes."""

    bbox = hou.BoundingRect()
    for node in nodes:
        bbox.enlargeToContain(node.position())
        bbox.enlargeToContain(node.position() + node.size())
    return bbox


def layout_nodes(nodes: Sequence[hou.Node], margin: hou.Vector2 | None = None) -> None:
    """Lay out the nodes in an empty area of the NetworkEditor."""

    if not nodes:
        return

    if margin is None:
        margin = hou.Vector2(1, 0)

    parent = nodes[0].parent()
    if parent is None:
        return

    all_items = parent.allItems()
    existing_items = [item for item in all_items if item not in nodes]
    existing_bbox = get_bounding_box(existing_items)

    loaded_bbox = get_bounding_box(nodes)

    if existing_bbox.isValid():
        target_position = existing_bbox.max() + margin
        source_position = hou.Vector2(loaded_bbox.min().x(), loaded_bbox.max().y())
        offset = target_position - source_position
        for node in nodes:
            node.move(offset)


def localize_file(file: str, destination: str = LOCALIZE_DESTINATION) -> str:
    """
    Localize the file to a destination.
    By default, localize into the directory containing the current scene file.
    """

    if not destination:
        raise ValueError(f'invalid destination: {destination!r}')

    normpath = os.path.normpath(os.path.expandvars(destination))
    source_dir_name = os.path.basename(os.path.dirname(file))
    target_dir = os.path.join(normpath, source_dir_name)

    # Copy
    logger.debug(f'Localizing file {file!r} to {target_dir!r} ...')
    os.makedirs(target_dir, exist_ok=True)
    destination_file = shutil.copy(file, target_dir)

    # Make relative
    project_dir = os.path.dirname(os.path.normpath(hou.hipFile.path()))
    return destination_file.replace(project_dir, '$HIP')
