"""µKernel branch ``photonics``: owner of the material registry.

The branch publishes the ``photonics.materials`` capability (a ``phot_materials.Registry``) so that
solver leaves resolve materials through the service registry instead of importing each other.
"""
from pathlib import Path

from fastapi import HTTPException
from phot_materials import DEFAULT
from ukernel import Module


def setup(ctx):
    ctx.provide("photonics.materials", DEFAULT)

    @ctx.router.get("/materials")
    def materials():
        return [m.to_dict() for m in DEFAULT.all()]

    @ctx.router.get("/materials/{mid}")
    def material(mid: str):
        try:
            return DEFAULT.get(mid).to_dict()
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc


def module():
    return Module("photonics", "Photonics", "branch", provides=("photonics.materials",),
                  assets=Path(__file__).parent / "static", setup=setup, permission="photonics.read", icon="chart")
