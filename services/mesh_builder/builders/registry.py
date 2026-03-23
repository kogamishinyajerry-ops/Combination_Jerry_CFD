"""
Mesh Builder Registry

Registry pattern for mesh builders. Allows dynamic builder registration
and retrieval by build mode.
"""

from typing import Dict, Type, Optional

from ..schemas import MeshBuildMode
from .base import BaseMeshBuilder


class MeshBuilderRegistry:
    """
    Registry for mesh builders.

    Implements the registry pattern to allow dynamic registration and
    retrieval of mesh builders.
    """

    # Class-level registry storage
    _builders: Dict[str, Type[BaseMeshBuilder]] = {}

    @classmethod
    def register(cls, builder_class: Type[BaseMeshBuilder]) -> Type[BaseMeshBuilder]:
        """
        Register a mesh builder class.

        This is intended to be used as a decorator:

            @MeshBuilderRegistry.register
            class GmshBuilder(BaseMeshBuilder):
                build_mode = MeshBuildMode.GMSH
                ...

        Args:
            builder_class: Builder class to register

        Returns:
            The same builder class (for decorator chaining)
        """
        if builder_class.build_mode is None:
            raise ValueError(
                f"Builder class {builder_class.__name__} must define build_mode"
            )

        mode_value = builder_class.build_mode.value
        if mode_value in cls._builders:
            raise ValueError(
                f"Build mode {mode_value} is already registered "
                f"with {cls._builders[mode_value].__name__}"
            )

        cls._builders[mode_value] = builder_class
        return builder_class

    @classmethod
    def get_builder(cls, build_mode: MeshBuildMode) -> Optional[Type[BaseMeshBuilder]]:
        """
        Get a builder class by build mode.

        Args:
            build_mode: Mesh building mode

        Returns:
            Builder class or None if not registered
        """
        return cls._builders.get(build_mode.value)

    @classmethod
    def create_builder(
        cls,
        build_mode: MeshBuildMode,
        config: Optional[Any] = None
    ) -> Optional[BaseMeshBuilder]:
        """
        Create a builder instance by build mode.

        Args:
            build_mode: Mesh building mode
            config: Builder-specific configuration

        Returns:
            Builder instance or None if mode not registered
        """
        builder_class = cls.get_builder(build_mode)
        if builder_class is None:
            return None

        return builder_class(config=config)

    @classmethod
    def list_registered_modes(cls) -> list[str]:
        """
        Get list of registered build modes.

        Returns:
            List of registered mode identifiers
        """
        return list(cls._builders.keys())

    @classmethod
    def is_registered(cls, build_mode: MeshBuildMode) -> bool:
        """
        Check if a build mode is registered.

        Args:
            build_mode: Mesh building mode

        Returns:
            True if registered
        """
        return build_mode.value in cls._builders

    @classmethod
    def clear(cls) -> None:
        """Clear all registered builders (mainly for testing)"""
        cls._builders.clear()


# =============================================================================
# Decorator for easy registration
# =============================================================================

def register_mesh_builder(builder_class: Type[BaseMeshBuilder]) -> Type[BaseMeshBuilder]:
    """
    Decorator for registering mesh builders.

    Usage:
        @register_mesh_builder
        class GmshBuilder(BaseMeshBuilder):
            build_mode = MeshBuildMode.GMSH
            ...
    """
    return MeshBuilderRegistry.register(builder_class)
