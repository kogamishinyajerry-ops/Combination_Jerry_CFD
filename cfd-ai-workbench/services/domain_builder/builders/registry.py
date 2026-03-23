"""
Registry for domain builders.

Provides decorator-based registration and centralized
access to domain builders by mode.
"""

from typing import Optional, Type, Dict

from ..schemas import DomainBuildMode
from .base import BaseDomainBuilder


class DomainBuilderRegistry:
    """
    Central registry for domain builders.

    Builders are registered using the @register_domain_builder decorator
    and can be retrieved by their build_mode.
    """

    _builders: Dict[DomainBuildMode, Type[BaseDomainBuilder]] = {}

    @classmethod
    def bootstrap(cls) -> None:
        """Import built-in builders so decorator registration can run."""
        if cls._builders:
            return
        from . import external_flow_builder  # noqa: F401
        from . import internal_flow_builder  # noqa: F401

    @classmethod
    def register(
        cls, builder_class: Type[BaseDomainBuilder]
    ) -> Type[BaseDomainBuilder]:
        """
        Register a domain builder class.

        Args:
            builder_class: Builder class to register

        Returns:
            The builder class (for decorator use)

        Raises:
            ValueError: If builder_mode is already registered
        """
        mode = builder_class.build_mode
        if mode is None:
            raise ValueError(
                f"Builder {builder_class.__name__} must define build_mode"
            )

        if mode in cls._builders:
            raise ValueError(
                f"Build mode {mode.value} already registered "
                f"with {cls._builders[mode].__name__}"
            )

        cls._builders[mode] = builder_class
        return builder_class

    @classmethod
    def get_builder(
        cls, mode: DomainBuildMode
    ) -> Optional[BaseDomainBuilder]:
        """
        Get a builder instance by mode.

        Args:
            mode: Build mode to retrieve

        Returns:
            Builder instance or None if not found
        """
        cls.bootstrap()
        builder_class = cls._builders.get(mode)
        if builder_class is None:
            return None
        return builder_class()

    @classmethod
    def list_builders(cls) -> Dict[DomainBuildMode, str]:
        """
        List all registered builders.

        Returns:
            Dict mapping build_mode to builder name
        """
        cls.bootstrap()
        return {
            mode: builder.name
            for mode, builder in cls._builders.items()
        }

    @classmethod
    def clear(cls) -> None:
        """Clear all registered builders (mainly for testing)."""
        cls._builders.clear()


def register_domain_builder(builder_class: Type[BaseDomainBuilder]) -> Type[BaseDomainBuilder]:
    """
    Decorator to register a domain builder.

    Usage:
        @register_domain_builder
        class ExternalFlowBuilder(BaseDomainBuilder):
            build_mode = DomainBuildMode.EXTERNAL_FLOW
            ...
    """
    return DomainBuilderRegistry.register(builder_class)
