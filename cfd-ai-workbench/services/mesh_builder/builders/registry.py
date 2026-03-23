"""Registry for Step 4 mesh builders."""

from __future__ import annotations

from typing import Any

from services.mesh_builder.schemas import MeshBuildMode
from .base import BaseMeshBuilder


class MeshBuilderRegistry:
    _builders: dict[str, type[BaseMeshBuilder]] = {}
    _bootstrapped = False

    @classmethod
    def register(cls, builder_class: type[BaseMeshBuilder]) -> type[BaseMeshBuilder]:
        if builder_class.build_mode is None:
            raise ValueError(f"Builder {builder_class.__name__} must define build_mode")
        cls._builders[builder_class.build_mode.value] = builder_class
        return builder_class

    @classmethod
    def bootstrap(cls) -> None:
        if cls._bootstrapped:
            return
        from . import gmsh_builder as _gmsh_builder  # noqa: F401
        from . import snappy_builder as _snappy_builder  # noqa: F401

        cls._bootstrapped = True

    @classmethod
    def get_builder(cls, build_mode: MeshBuildMode) -> type[BaseMeshBuilder] | None:
        cls.bootstrap()
        return cls._builders.get(build_mode.value)

    @classmethod
    def create_builder(
        cls,
        build_mode: MeshBuildMode,
        config: Any | None = None,
    ) -> BaseMeshBuilder | None:
        builder_class = cls.get_builder(build_mode)
        if builder_class is None:
            return None
        return builder_class(config=config)

    @classmethod
    def is_registered(cls, build_mode: MeshBuildMode) -> bool:
        cls.bootstrap()
        return build_mode.value in cls._builders


def register_mesh_builder(builder_class: type[BaseMeshBuilder]) -> type[BaseMeshBuilder]:
    return MeshBuilderRegistry.register(builder_class)
