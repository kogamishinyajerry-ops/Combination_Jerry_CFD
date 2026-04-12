"""FvSchemes Writer - Generates system/fvSchemes"""

from typing import Dict, Any, List, Optional
from pathlib import Path

from .base import BaseWriter
from ..schemas import DirectoryWriteResult, FileWriteResult, WriteStatus, CaseWriteContext


class FvSchemesWriter(BaseWriter):
    """
    Writer for system/fvSchemes file.

    Defines discretization schemes for:
    - Time derivatives (ddtSchemes)
    - Gradient terms (gradSchemes)
    - Divergence terms (divSchemes)
    - Laplacian terms (laplacianSchemes)
    - Interpolation schemes (interpolationSchemes)
    - Surface normal gradient schemes (snGradSchemes)

    v1 supported schemes:
    - Steady-state (Euler) for ddt
    - Gauss linear family for spatial terms
    - Corrected schemes for non-orthogonal meshes

    v1 limitations:
    - Higher-order schemes (QUICK, UMIST) reserved
    - Specialized schemes for specific physics not implemented
    """

    # Default scheme profiles for v1
    DEFAULT_SCHEMES = {
        "ddt": "steadyState",
        "grad": "Gauss linear",
        "div": "Gauss linear",
        "laplacian": "Gauss linear corrected",
        "interpolation": "linear",
        "snGrad": "corrected",
    }

    # Field-specific divergence schemes
    DIV_SCHEMES = {
        "U": "Gauss linear",
        "k": "Gauss linear",
        "epsilon": "Gauss linear",
        "nut": "Gauss linear",
    }

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write fvSchemes file to system/ directory"""
        system_dir = self._create_directory(ctx, "system")

        result = self._write_fv_schemes(ctx, system_dir)

        return DirectoryWriteResult(
            directory="system",
            file_results=[result],
            total_files=1,
            successful=1 if result.status == WriteStatus.SUCCESS else 0,
            failed=1 if result.status == WriteStatus.FAILED else 0,
        )

    def get_directory_name(self) -> str:
        return "system"

    def _write_fv_schemes(
        self,
        ctx: CaseWriteContext,
        system_dir: Path,
    ) -> FileWriteResult:
        """Write fvSchemes file"""
        content = self._generate_content(ctx)
        file_path = system_dir / "fvSchemes"
        return self._write_file(file_path, content, ctx)

    def _generate_content(self, ctx: CaseWriteContext) -> str:
        """Generate fvSchemes content"""
        # Get numerical settings from case_plan
        numerical_settings = ctx.case_plan.get("numerical_settings", {})

        # Get temporal mode
        temporal_mode = ctx.case_plan.get("temporal_mode", "steady")

        return self._format_fv_schemes(numerical_settings, temporal_mode)

    def _format_fv_schemes(
        self,
        numerical_settings: Dict[str, Any],
        temporal_mode: str,
    ) -> str:
        """Format complete fvSchemes file"""
        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="fvSchemes",
                location="system",
            ),
            self._format_ddt_schemes(temporal_mode),
            "",
            self._format_grad_schemes(numerical_settings),
            "",
            self._format_div_schemes(numerical_settings),
            "",
            self._format_laplacian_schemes(numerical_settings),
            "",
            self._format_interpolation_schemes(),
            "",
            self._format_sngrad_schemes(),
            "",
            self._format_footer(),
        ]

        return "\n".join(lines)

    def _format_ddt_schemes(self, temporal_mode: str) -> str:
        """Format ddtSchemes section"""
        if temporal_mode == "steady":
            default_scheme = "steadyState"
        else:
            # Transient (reserved in v1)
            default_scheme = "Euler"

        return f"""ddtSchemes
{{
    default     {default_scheme};
}}"""

    def _format_grad_schemes(self, numerical_settings: Dict[str, Any]) -> str:
        """Format gradSchemes section"""
        grad_scheme = numerical_settings.get(
            "grad_schemes_profile",
            self.DEFAULT_SCHEMES["grad"]
        )

        return f"""gradSchemes
{{
    default     {grad_scheme};
    grad(U)     {grad_scheme};
}}"""

    def _format_div_schemes(self, numerical_settings: Dict[str, Any]) -> str:
        """Format divSchemes section"""
        profile = str(numerical_settings.get("div_schemes_profile", "")).strip().lower()
        if profile == "upwind":
            return """divSchemes
{
    default     none;
    div(phi,U)  bounded Gauss upwind;
    div(phi,k)  bounded Gauss upwind;
    div(phi,epsilon)  bounded Gauss upwind;
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
}"""
        return """divSchemes
{
    default     none;
    div(phi,U)  bounded Gauss linearUpwind grad(U);
    div(phi,k)  bounded Gauss limitedLinear 1;
    div(phi,epsilon)  bounded Gauss limitedLinear 1;
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
}"""

    def _format_laplacian_schemes(self, numerical_settings: Dict[str, Any]) -> str:
        """Format laplacianSchemes section"""
        laplacian_scheme = numerical_settings.get(
            "laplacian_profile",
            self.DEFAULT_SCHEMES["laplacian"]
        )

        return f"""laplacianSchemes
{{
    default         {laplacian_scheme};
    laplacian(nu,U) {laplacian_scheme};
    laplacian(nuEff,U) {laplacian_scheme};
    laplacian((1|A(U)),p) {laplacian_scheme};
    laplacian(DkEff,k) {laplacian_scheme};
    laplacian(DepsilonEff,epsilon) {laplacian_scheme};
}}"""

    def _format_interpolation_schemes(self) -> str:
        """Format interpolationSchemes section"""
        return f"""interpolationSchemes
{{
    default     {self.DEFAULT_SCHEMES["interpolation"]};
}}"""

    def _format_sngrad_schemes(self) -> str:
        """Format snGradSchemes section"""
        return f"""snGradSchemes
{{
    default     {self.DEFAULT_SCHEMES["snGrad"]};
}}"""

    def _format_footer(self) -> str:
        """Format file footer"""
        return "\n// ************************************************************************* //"


class LimitedFvSchemesWriter(FvSchemesWriter):
    """
    Writer for high-resolution schemes with limiters (reserved in v1).

    TODO: Implement limited schemes for better stability:
    - vanLeer
    - vanAlbada
    - UMIST
    - SUPERBEE
    """

    def _format_div_schemes(self, numerical_settings: Dict[str, Any]) -> str:
        """Format divSchemes with limiters (reserved)"""
        return """divSchemes
{
    // Limited schemes are reserved in v1
    // TODO: Implement limited schemes for better convection stability
    // Available limiters:
    //   - vanLeer
    //   - vanAlbada
    //   - UMIST
    //   - SUPERBEE
    //
    // For now, using basic linear upwind
    div(phi,U)  Gauss linear;
    div(phi,k)  Gauss linear;
    div(phi,epsilon)  Gauss linear;
}"""


class UpwindFvSchemesWriter(FvSchemesWriter):
    """
    Writer for first-order upwind schemes.

    More stable but less accurate. Used for:
    - Initial convergence
    - Highly convective flows
    """

    def _format_div_schemes(self, numerical_settings: Dict[str, Any]) -> str:
        """Format divSchemes with upwind"""
        return """divSchemes
{
    div(phi,U)  Gauss upwind;
    div(phi,k)  Gauss upwind;
    div(phi,epsilon)  Gauss upwind;
}"""
