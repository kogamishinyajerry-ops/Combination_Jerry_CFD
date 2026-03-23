"""Transport Properties Writer - Generates constant/transportProperties"""

from typing import Dict, Any
from pathlib import Path

from .base import BaseWriter
from ..schemas import DirectoryWriteResult, FileWriteResult, WriteStatus, CaseWriteContext


class TransportPropertiesWriter(BaseWriter):
    """
    Writer for constant/transportProperties file.

    v1 supported:
    - Newtonian fluid model
    - Incompressible flow (kinematic viscosity only)
    - Predefined air and water properties

    v1 limitations:
    - Non-Newtonian models not implemented
    - Compressible transport properties not implemented
    - Multi-component transport not implemented
    """

    # Predefined transport properties for common fluids
    FLUID_PROPERTIES = {
        "air": {
            "transport_model": "Newtonian",
            "nu": 1.5e-5,  # m^2/s at 15°C
            "rho": 1.225,   # kg/m^3 at 15°C (for reference)
            "notes": "Standard air properties at 15°C, 1 atm",
        },
        "water": {
            "transport_model": "Newtonian",
            "nu": 1.004e-6,  # m^2/s at 20°C
            "rho": 998.2,    # kg/m^3 at 20°C
            "notes": "Standard water properties at 20°C, 1 atm",
        },
    }

    def write_directory(self, ctx: CaseWriteContext) -> DirectoryWriteResult:
        """Write transportProperties file to constant/ directory"""
        constant_dir = self._create_directory(ctx, "constant")

        result = self._write_transport_properties(ctx, constant_dir)

        return DirectoryWriteResult(
            directory="constant",
            file_results=[result],
            total_files=1,
            successful=1 if result.status == WriteStatus.SUCCESS else 0,
            failed=1 if result.status == WriteStatus.FAILED else 0,
        )

    def get_directory_name(self) -> str:
        return "constant"

    def _write_transport_properties(
        self,
        ctx: CaseWriteContext,
        constant_dir: Path,
    ) -> FileWriteResult:
        """Write transportProperties file"""
        content = self._generate_content(ctx)
        file_path = constant_dir / "transportProperties"
        return self._write_file(file_path, content, ctx)

    def _generate_content(self, ctx: CaseWriteContext) -> str:
        """Generate transportProperties content"""
        # Get physical properties from case_plan
        physical_props = ctx.case_plan.get("physical_properties", {})

        # Determine fluid type and properties
        fluid_name = physical_props.get("fluid_name", "air")
        if isinstance(fluid_name, str):
            fluid_type = fluid_name.lower()
        else:
            fluid_type = "air"

        # Get predefined properties or use user-specified
        if fluid_type in self.FLUID_PROPERTIES:
            props = self.FLUID_PROPERTIES[fluid_type]
            transport_model = props["transport_model"]
            nu = props["nu"]
        else:
            # Use user-specified or default
            transport_model = "Newtonian"
            nu = physical_props.get("kinematic_viscosity", 1.5e-5)

        return self._format_transport_properties(transport_model, nu)

    def _format_transport_properties(self, transport_model: str, nu: float) -> str:
        """Format complete transportProperties file"""
        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="transportProperties",
                location="constant",
            ),
            self._format_transport_model(transport_model, nu),
            self._format_footer(),
        ]

        return "\n".join(lines)

    def _format_transport_model(self, model: str, nu: float) -> str:
        """Format transport model section"""
        if model == "Newtonian":
            return f"""transportModel  {model};

nu              [0 2 -1 0 0 0 0]  {nu};"""
        else:
            # v1: Non-Newtonian models reserved
            return f"""transportModel  {model};

// TODO: Implement {model} transport properties
// v1 limitation: Only Newtonian model is fully supported
// Falling back to Newtonian with default viscosity

nu              [0 2 -1 0 0 0 0]  1.5e-5;"""

    def _format_footer(self) -> str:
        """Format file footer"""
        return "\n// ************************************************************************* //"


class CrossPowerLawTransportWriter(TransportPropertiesWriter):
    """
    Writer for Cross Power Law transport model (reserved in v1).

    TODO: Implement Cross Power Law model for non-Newtonian fluids
    """

    def _generate_content(self, ctx: CaseWriteContext) -> str:
        """Generate Cross Power Law transport properties"""
        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="transportProperties",
                location="constant",
            ),
            """// Cross Power Law transport model (reserved in v1)
//
// TODO: Implement Cross Power Law model
// Requires parameters:
//   - nu0: zero-shear viscosity
//   - m: power law index
//   - tau0: yield stress threshold
//   - k: consistency index

transportModel  CrossPowerLaw;

// Placeholder parameters
CrossPowerLawCoeffs
{
    nu0         [0 2 -1 0 0 0 0]  1e-06;
    m           [-]                1;
    tau0        [0 2 -2 0 0 0 0]  0;
    k           [-]                0;
}

// v1 limitation: Cross Power Law model not implemented
// Falling back to Newtonian

nu              [0 2 -1 0 0 0 0]  1.5e-5;""",
            self._format_footer(),
        ]

        return "\n".join(lines)


class BirdCarreauTransportWriter(TransportPropertiesWriter):
    """
    Writer for Bird-Carreau transport model (reserved in v1).

    TODO: Implement Bird-Carreau model for shear-thinning fluids
    """

    def _generate_content(self, ctx: CaseWriteContext) -> str:
        """Generate Bird-Carreau transport properties"""
        lines = [
            self._format_foam_header(
                file_class="dictionary",
                object="transportProperties",
                location="constant",
            ),
            """// Bird-Carreau transport model (reserved in v1)
//
// TODO: Implement Bird-Carreau model
// Requires parameters:
//   - nu0: zero-shear viscosity
//   - nuInf: infinite-shear viscosity
//   - k: time constant
//   - n: power law index

transportModel  BirdCarreau;

// Placeholder parameters
BirdCarreauCoeffs
{
    nu0         [0 2 -1 0 0 0 0]  1e-06;
    nuInf       [0 2 -1 0 0 0 0]  1e-06;
    k           [0 0 1 0 0 0 0]   0;
    n           [-]                1;
}

// v1 limitation: Bird-Carreau model not implemented
// Falling back to Newtonian

nu              [0 2 -1 0 0 0 0]  1.5e-5;""",
            self._format_footer(),
        ]

        return "\n".join(lines)
