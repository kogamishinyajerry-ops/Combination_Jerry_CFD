"""
Gmsh Quality Operations Adapter

Provides mesh quality computation using Gmsh.
"""

from typing import Optional, List, Tuple
import numpy as np


class GmshQualityAdapter:
    """
    Adapter for Gmsh quality operations.

    Computes mesh quality metrics using Gmsh's built-in quality measures.
    """

    def __init__(self, gmsh_model: Any):
        """
        Initialize quality adapter.

        Args:
            gmsh_model: Gmsh model object
        """
        self.model = gmsh_model

    def compute_element_qualities(
        self,
        quality_measure: str = "eta",
    ) -> Tuple[bool, Optional[List[float]], List[str]]:
        """
        Compute element quality metrics.

        Args:
            quality_measure: Quality measure to use
                - "eta": Eta metric (0-1, 1 is ideal) for 3D
                - "rho": Rho metric (0-1, 1 is ideal) for 2D
                - "minangle": Minimum angle
                - "maxangle": Maximum angle

        Returns:
            Tuple of (success, qualities, messages)
        """
        messages = []

        try:
            # Get element types
            element_types = self.model.mesh.getElementTypes()

            if not element_types:
                return False, None, ["No elements found"]

            all_qualities = []

            for element_type in element_types:
                try:
                    # Get element tags for this type
                    element_tags = self.model.mesh.getElements()[0][element_types.index(element_type)]

                    if not element_tags:
                        continue

                    # Compute qualities
                    qualities = self.model.mesh.getQuality(element_type, element_tags, quality_measure)
                    all_qualities.extend(qualities)

                except Exception as e:
                    messages.append(f"Warning: Could not compute quality for type {element_type}: {str(e)}")
                    continue

            if not all_qualities:
                return False, None, ["No quality values computed"]

            return True, all_qualities, messages

        except Exception as e:
            return False, None, [f"Failed to compute qualities: {str(e)}"]

    def get_quality_statistics(
        self,
        quality_measure: str = "eta",
    ) -> Optional[dict]:
        """
        Get quality statistics summary.

        Args:
            quality_measure: Quality measure to use

        Returns:
            Dictionary with statistics or None
        """
        success, qualities, _ = self.compute_element_qualities(quality_measure)

        if not success or qualities is None:
            return None

        # Convert to numpy for easier computation
        q_array = np.array(qualities)

        return {
            'count': len(q_array),
            'min': float(np.min(q_array)),
            'max': float(np.max(q_array)),
            'mean': float(np.mean(q_array)),
            'median': float(np.median(q_array)),
            'std': float(np.std(q_array)),
            'q25': float(np.percentile(q_array, 25)),
            'q75': float(np.percentile(q_array, 75)),
        }

    def count_invalid_elements(
        self,
        threshold: float = 0.1,
        quality_measure: str = "eta",
    ) -> Tuple[int, int]:
        """
        Count invalid elements (below threshold).

        Args:
            threshold: Quality threshold
            quality_measure: Quality measure to use

        Returns:
            Tuple of (invalid_count, total_count)
        """
        success, qualities, _ = self.compute_element_qualities(quality_measure)

        if not success or qualities is None:
            return 0, 0

        total = len(qualities)
        invalid = sum(1 for q in qualities if q < threshold)

        return invalid, total

    def get_quality_distribution(
        self,
        quality_measure: str = "eta",
        bins: int = 10,
    ) -> Optional[dict]:
        """
        Get quality distribution histogram.

        Args:
            quality_measure: Quality measure to use
            bins: Number of histogram bins

        Returns:
            Dictionary with histogram data or None
        """
        success, qualities, _ = self.compute_element_qualities(quality_measure)

        if not success or qualities is None:
            return None

        q_array = np.array(qualities)

        # Compute histogram
        hist, bin_edges = np.histogram(q_array, bins=bins, range=(0, 1))

        return {
            'histogram': hist.tolist(),
            'bin_edges': bin_edges.tolist(),
            'bin_centers': ((bin_edges[:-1] + bin_edges[1:]) / 2).tolist(),
        }

    def check_mesh_quality(
        self,
        min_quality: float = 0.1,
        quality_measure: str = "eta",
    ) -> Tuple[bool, List[str]]:
        """
        Check if mesh meets quality criteria.

        Args:
            min_quality: Minimum acceptable quality
            quality_measure: Quality measure to use

        Returns:
            Tuple of (is_valid, messages)
        """
        messages = []

        # Get statistics
        stats = self.get_quality_statistics(quality_measure)

        if stats is None:
            return False, ["Could not compute quality statistics"]

        # Check minimum quality
        if stats['min'] < min_quality:
            messages.append(f"Minimum quality {stats['min']:.4f} below threshold {min_quality:.4f}")

        # Check for very low quality elements
        invalid, total = self.count_invalid_elements(min_quality, quality_measure)
        if invalid > 0:
            messages.append(f"Found {invalid} invalid elements (quality < {min_quality:.4f}) out of {total}")

        is_valid = len(messages) == 0

        if is_valid:
            messages.append(f"Mesh quality check passed (min quality: {stats['min']:.4f})")

        return is_valid, messages

    def get_boundary_info(self) -> Optional[dict]:
        """
        Get boundary group information.

        Returns:
            Dictionary with boundary info or None
        """
        try:
            # Get 2D physical groups (boundaries)
            boundary_groups = self.model.getPhysicalGroups(2)

            boundaries = []
            for dim, tag in boundary_groups:
                name = self.model.getPhysicalName(dim, tag)
                entities = self.model.getEntitiesForPhysicalGroup(dim, tag)

                # Count elements
                element_count = 0
                for entity_dim, entity_tag in entities:
                    try:
                        elem_tags = self.model.getElements()[0]
                        if elem_tags:
                            for type_tags in elem_tags:
                                element_count += len(type_tags)
                    except:
                        pass

                boundaries.append({
                    'tag': tag,
                    'name': name or f"boundary_{tag}",
                    'entity_count': len(entities),
                    'element_count': element_count,
                })

            return {
                'boundary_count': len(boundaries),
                'boundaries': boundaries,
            }

        except Exception:
            return None

    def get_volume_regions(self) -> Optional[dict]:
        """
        Get volume region information.

        Returns:
            Dictionary with volume region info or None
        """
        try:
            # Get 3D physical groups (volumes)
            volume_groups = self.model.getPhysicalGroups(3)

            volumes = []
            for dim, tag in volume_groups:
                name = self.model.getPhysicalName(dim, tag)
                entities = self.model.getEntitiesForPhysicalGroup(dim, tag)

                volumes.append({
                    'tag': tag,
                    'name': name or f"volume_{tag}",
                    'entity_count': len(entities),
                })

            return {
                'volume_count': len(volumes),
                'volumes': volumes,
            }

        except Exception:
            return None


# =============================================================================
# Convenience Functions
# =============================================================================

def compute_mesh_quality(gmsh_model: Any) -> Optional[dict]:
    """
    Convenience function to compute mesh quality.

    Args:
        gmsh_model: Gmsh model object

    Returns:
        Dictionary with quality metrics or None
    """
    adapter = GmshQualityAdapter(gmsh_model)
    return adapter.get_quality_statistics()


def check_mesh_quality(
    gmsh_model: Any,
    min_quality: float = 0.1,
) -> Tuple[bool, List[str]]:
    """
    Convenience function to check mesh quality.

    Args:
        gmsh_model: Gmsh model object
        min_quality: Minimum acceptable quality

    Returns:
        Tuple of (is_valid, messages)
    """
    adapter = GmshQualityAdapter(gmsh_model)
    return adapter.check_mesh_quality(min_quality=min_quality)
