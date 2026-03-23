"""DecomposePar Writer - Generates system/decomposeParDict for parallel runs"""

from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path

from .base import BaseWriter
from ..schemas import DirectoryWriteResult, FileWriteResult, WriteStatus, CaseWriteContext


class DecomposeParWriter(BaseWriter):
    """
    Writer for system/decomposeParDict file.

    Enables parallel OpenFOAM execution using domain decomposition.

    v1 supported:
    - scotch method (automatic decomposition)
    - simple method (manual decomposition)
    - Basic multi-core parallel execution

    v1 limitations:
    - hierarchical decomposition reserved
    - multi-level decomposition reserved
    - manual coefficient tuning reserved
    """

    # Decomposition methods
    METHODS = {
        "scotch": "scotch",           # Automatic graph-based (recommended)
        "ptscotch": "ptScotch",       # Parallel scotch (for large cases)
        "metis": "metis",             # METIS graph partitioner
        "manual": "simple",           # Manual specification
        "hierarchical": "hierarchical",  # Reserved in v1
    }

    # Default decomposition coefficients
    DEFAULT_COEFFICIENTS = {
        "scotch": {},
        "simple": {
            "n": "(4 2 1)",  # Default: 4x2x1 = 8 subdomains
        },
    }

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """
        Write decomposeParDict file to system/ directory.

        Only writes if decomposition is requested in write_options.
        """
        if not ctx.write_options.get("generate_decompose_par", False):
            return DirectoryWriteResult(
                directory="system",
                file_results=[],
                total_files=0,
            )

        system_dir = self._create_directory(ctx, "system")
        result = self._write_decompose_par_dict(ctx, system_dir)

        return DirectoryWriteResult(
            directory="system",
            file_results=[result],
            total_files=1,
            successful=1 if result.status == WriteStatus.SUCCESS else 0,
            failed=1 if result.status == WriteStatus.FAILED else 0,
        )

    def get_directory_name(self) -> str:
        return "system"

    def _write_decompose_par_dict(
        self,
        ctx: CaseWriteContext,
        system_dir: Path,
    ) -> FileWriteResult:
        """Write decomposeParDict file"""
        content = self._generate_content(ctx)
        file_path = system_dir / "decomposeParDict"
        return self._write_file(file_path, content, ctx)

    def _generate_content(self, ctx: CaseWriteContext) -> str:
        """Generate decomposeParDict content"""
        # Get decomposition settings
        num_subdomains = ctx.write_options.get("number_of_subdomains", 4)
        method = ctx.write_options.get("decomposition_method", "scotch")

        return self._format_decompose_par_dict(num_subdomains, method)

    def _format_decompose_par_dict(
        self,
        num_subdomains: int,
        method: str,
    ) -> str:
        """Format complete decomposeParDict file"""
        foam_method = self.METHODS.get(method, "scotch")

        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="decomposeParDict",
                location="system",
            ),
            "",
            f"numberOfSubdomains {num_subdomains};",
            "",
            self._format_method(foam_method, num_subdomains),
            "",
            self._format_footer(),
        ]

        return "\n".join(lines)

    def _format_method(self, foam_method: str, num_subdomains: int) -> str:
        """Format decomposition method section"""
        if foam_method == "scotch":
            return self._format_scotch()
        elif foam_method == "simple":
            return self._format_simple(num_subdomains)
        elif foam_method == "hierarchical":
            return self._format_hierarchical_reserved()
        else:
            return f"method          {foam_method};"

    def _format_scotch(self) -> str:
        """Format scotch method (recommended for v1)"""
        return """method          scotch;

// Scotch automatically balances the mesh
// No additional coefficients needed
// Works well for most mesh topologies"""

    def _format_simple(self, num_subdomains: int) -> str:
        """Format simple manual decomposition"""
        # Calculate a reasonable decomposition for the number of subdomains
        factors = self._factorize(num_subdomains)

        return f"""method          simple;

// Manual decomposition coefficients
// Format: (nx ny nz) where nx*ny*nz = numberOfSubdomains
simpleCoeffs
{{
    n               ({factors[0]} {factors[1]} {factors[2]});
}}

// Note: Simple decomposition uses Cartesian splitting
// May not be optimal for complex geometries
// Consider using scotch for better load balancing"""

    def _format_hierarchical_reserved(self) -> str:
        """Format hierarchical method (reserved in v1)"""
        return """// Hierarchical decomposition is reserved in v1
// TODO: Implement hierarchical decomposition for:
//   - Large-scale parallel cases
//   - Complex geometries requiring multi-level decomposition
//
// Hierarchical allows combining decomposition methods:
//   Example: Use scotch for main domain, then simple for sub-domains
//
// For now, falling back to scotch

method          scotch;"""

    def _factorize(self, n: int) -> Tuple[int, int, int]:
        """
        Factorize a number into 3 factors for decomposition.

        Returns (nx, ny, nz) such that nx * ny * nz = n
        Tries to make the factors as balanced as possible.
        """
        # Simple factorization for v1
        if n <= 0:
            return (1, 1, 1)

        # Find factors
        for nz in range(int(n ** (1/3)), 0, -1):
            if n % nz == 0:
                n2 = n // nz
                for ny in range(int(n2 ** 0.5), 0, -1):
                    if n2 % ny == 0:
                        nx = n2 // ny
                        return (nx, ny, nz)

        # Fallback
        return (n, 1, 1)


class DecomposeParWriterWithCoefficients(DecomposeParWriter):
    """
    Writer with manual coefficient specification.

    Allows fine-tuning of decomposition coefficients.
    """

    def _format_simple(self, num_subdomains: int) -> str:
        """Format simple decomposition with explicit coefficients"""
        # Get user-specified coefficients if available
        # For v1, use auto-calculated
        factors = self._factorize(num_subdomains)

        return f"""method          simple;

simpleCoeffs
{{
    n               ({factors[0]} {factors[1]} {factors[2]});

    // Additional delta settings for hierarchical decomposition (reserved)
    // delta           0.001;
}}

// v1 note: Simple decomposition may not be optimal
// Consider scotch for automatic load balancing"""


class PtScotchDecomposeWriter(DecomposeParWriter):
    """
    Writer for parallel Scotch decomposition.

    Uses ptScotch for very large meshes (>10M cells).
    Reserved in v1 but available for future scaling.
    """

    def _format_scotch(self) -> str:
        """Format ptScotch method (reserved in v1)"""
        return """// ptScotch is reserved for very large cases (>10M cells)
// TODO: Implement ptScotch for large-scale parallel runs
//
// ptScotch runs the scotch decomposition in parallel
// Requires OpenMPI with scotch support
//
// For now, using standard scotch

method          scotch;

// For ptScotch (future):
// method          ptScotch;
//
// ptScotchCoeffs
// {
//     processorWeights
//     (
//         1
//         1
//         1
//         1
//     );
// }"""


class MetisDecomposeWriter(DecomposeParWriter):
    """
    Writer for METIS decomposition.

    Alternative to scotch, requires METIS library.
    Reserved in v1.
    """

    def _format_method(self, foam_method: str, num_subdomains: int) -> str:
        """Format METIS method (reserved in v1)"""
        return """// METIS decomposition is reserved in v1
// TODO: Implement METIS as alternative to scotch
//
// METIS requires external library installation
// May offer different load balancing characteristics
//
// For now, using scotch

method          scotch;"""
