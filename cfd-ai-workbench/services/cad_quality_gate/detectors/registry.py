"""
Detector registry for CAD Quality Gate.

This module provides a central registry for all detectors, allowing
dynamic registration, discovery, and execution.
"""

from typing import Type, Optional
from .base import BaseDetector, DetectorMetadata


class DetectorRegistry:
    """
    Central registry for CAD quality detectors.

    Allows detectors to be registered by name and retrieved for execution.
    """

    _detectors: dict[str, Type[BaseDetector]] = {}
    _metadata: dict[str, DetectorMetadata] = {}

    @classmethod
    def register(cls, detector_class: Type[BaseDetector]) -> Type[BaseDetector]:
        """
        Register a detector class.

        Can be used as a decorator:

            @DetectorRegistry.register
            class MyDetector(BaseDetector):
                ...

        Args:
            detector_class: Detector class to register

        Returns:
            The same detector class (for decorator use)
        """
        if not detector_class.metadata:
            raise ValueError(f"{detector_class.__name__} must define metadata")

        name = detector_class.metadata.name

        if name in cls._detectors:
            raise ValueError(f"Detector '{name}' already registered")

        cls._detectors[name] = detector_class
        cls._metadata[name] = detector_class.metadata

        return detector_class

    @classmethod
    def get(cls, name: str) -> Optional[Type[BaseDetector]]:
        """
        Get a detector class by name.

        Args:
            name: Detector name

        Returns:
            Detector class or None if not found
        """
        return cls._detectors.get(name)

    @classmethod
    def create(cls, name: str, config):
        """
        Create an instance of a detector.

        Args:
            name: Detector name
            config: Detector configuration

        Returns:
            Detector instance

        Raises:
            ValueError: If detector not found
        """
        detector_class = cls.get(name)
        if not detector_class:
            raise ValueError(f"Detector '{name}' not found")

        return detector_class(config)

    @classmethod
    def list_detectors(cls) -> list[str]:
        """Get list of all registered detector names."""
        return list(cls._detectors.keys())

    @classmethod
    def get_metadata(cls, name: str) -> Optional[DetectorMetadata]:
        """
        Get metadata for a detector.

        Args:
            name: Detector name

        Returns:
            Detector metadata or None if not found
        """
        return cls._metadata.get(name)

    @classmethod
    def get_all_metadata(cls) -> dict[str, DetectorMetadata]:
        """Get metadata for all registered detectors."""
        return cls._metadata.copy()

    @classmethod
    def is_registered(cls, name: str) -> bool:
        """Check if a detector is registered."""
        return name in cls._detectors

    @classmethod
    def clear(cls) -> None:
        """Clear all registered detectors (mainly for testing)."""
        cls._detectors.clear()
        cls._metadata.clear()


def register_detector(detector_class: Type[BaseDetector]) -> Type[BaseDetector]:
    """
    Convenience function for registering detectors.

    Usage as decorator:
        @register_detector
        class MyDetector(BaseDetector):
            ...
    """
    return DetectorRegistry.register(detector_class)
