"""OpenFOAM Dictionary I/O Adapter

Provides isolation for reading and writing OpenFOAM dictionary files.
This adapter layer allows the service layer to remain independent of
OpenFOAM-specific file format details.
"""

from typing import Dict, Any, List, Optional, Union
from pathlib import Path
import re


class FoamDictionaryIO:
    """
    Adapter for reading and writing OpenFOAM dictionary files.

    Handles:
    - Parsing OpenFOAM dictionary format
    - Writing OpenFOAM dictionary format
    - Header/footer formatting
    - Dimension formatting
    - Field formatting

    v1 scope:
    - Basic dictionary read/write
    - Field file support (volScalarField, volVectorField)
    - System file support (controlDict, fvSchemes, fvSolution)

    v1 limitations:
    - Does not support #calc directives
    - Does not support macros
    - Does not support include directives
    """

    # OpenFOAM standard header
    STANDARD_HEADER = """/*--------------------------------*- C++ -*----------------------------------*\\
| =========                 |                                                 |
| \\\\      /  F ield         | OpenFOAM: The Open Source CFD Toolbox           |
|  \\\\    /   O peration     | Version:  v2112                                 |
|   \\\\  /    A nd           | Web:      www.openfoam.com                      |
|    \\\\/     M anipulation  |                                                 |
\\*---------------------------------------------------------------------------*/"""

    # Standard footer
    STANDARD_FOOTER = "// ************************************************************************* //"

    # Field class names
    FIELD_CLASSES = {
        "volScalarField",
        "volVectorField",
        "volTensorField",
        "volSymmTensorField",
        "surfaceScalarField",
        "surfaceVectorField",
        "pointScalarField",
        "pointVectorField",
    }

    def __init__(self, version: str = "2.0", format_type: str = "ascii"):
        self.version = version
        self.format_type = format_type

    def read_dictionary(self, file_path: Path) -> Dict[str, Any]:
        """
        Read an OpenFOAM dictionary file.

        Args:
            file_path: Path to the dictionary file

        Returns:
            Parsed dictionary as Python dict

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file format is invalid
        """
        if not file_path.exists():
            raise FileNotFoundError(f"Dictionary file not found: {file_path}")

        content = file_path.read_text(encoding='utf-8')
        return self.parse_dictionary(content)

    def parse_dictionary(self, content: str) -> Dict[str, Any]:
        """
        Parse OpenFOAM dictionary content.

        Args:
            content: Raw file content

        Returns:
            Parsed dictionary
        """
        result = {}

        # Remove header and footer
        content = self._strip_header_footer(content)

        # Remove comments
        content = self._remove_comments(content)

        # Parse key-value pairs
        # This is a simplified parser for v1
        # TODO: Implement full OpenFOAM dictionary parser for nested structures

        lines = content.split('\n')
        for line in lines:
            line = line.strip()
            if not line or line.startswith('//'):
                continue

            # Simple key-value parsing
            if ';' in line:
                parts = line.split(';', 1)
                key_value = parts[0].strip()
                if ' ' in key_value:
                    key, value = key_value.split(maxsplit=1)
                    result[key] = self._parse_value(value)

        return result

    def write_dictionary(
        self,
        file_path: Path,
        data: Dict[str, Any],
        file_class: str = "dictionary",
        object_name: str = "dictionary",
        location: str = "",
    ) -> None:
        """
        Write an OpenFOAM dictionary file.

        Args:
            file_path: Output file path
            data: Dictionary data to write
            file_class: OpenFOAM class (e.g., volScalarField, dictionary)
            object_name: OpenFOAM object name
            location: File location (e.g., "0", "constant", "system")
        """
        content = self.format_dictionary(data, file_class, object_name, location)
        file_path.write_text(content, encoding='utf-8')

    def format_dictionary(
        self,
        data: Dict[str, Any],
        file_class: str = "dictionary",
        object_name: str = "dictionary",
        location: str = "",
    ) -> str:
        """
        Format data as OpenFOAM dictionary content.

        Args:
            data: Dictionary data
            file_class: OpenFOAM class
            object_name: Object name
            location: File location

        Returns:
            Formatted dictionary content
        """
        lines = []

        # Header
        lines.append(self._format_header(file_class, object_name, location))

        # Body
        for key, value in data.items():
            lines.append(self._format_entry(key, value))

        # Footer
        lines.append(self.STANDARD_FOOTER)

        return '\n\n'.join(lines)

    def format_field_file(
        self,
        field_name: str,
        field_class: str,
        dimensions: List[int],
        internal_field: Any,
        boundary_field: Dict[str, Dict[str, Any]],
        location: str = "0",
    ) -> str:
        """
        Format a complete OpenFOAM field file.

        Args:
            field_name: Field name (U, p, k, epsilon, nut)
            field_class: Field class (volScalarField, volVectorField, etc.)
            dimensions: Dimension array [mass, length, time, ...]
            internal_field: Internal field value
            boundary_field: Boundary field dictionary
            location: Directory location

        Returns:
            Complete field file content
        """
        lines = []

        # Header
        lines.append(self._format_header(field_class, field_name, location))
        lines.append("")

        # Dimensions
        lines.append(f"dimensions {self._format_dimensions(dimensions)};")
        lines.append("")

        # Internal field
        lines.append(f"internalField {self._format_field_value(internal_field)};")
        lines.append("")

        # Boundary field
        lines.append(self._format_boundary_field(boundary_field))
        lines.append("")

        # Footer
        lines.append(self.STANDARD_FOOTER)

        return '\n'.join(lines)

    def _format_header(
        self,
        file_class: str,
        object_name: str,
        location: str,
    ) -> str:
        """Format FoamFile header"""
        lines = [
            self.STANDARD_HEADER,
            "",
            "FoamFile",
            "{",
            f"    version     {self.version};",
            f"    format      {self.format_type};",
            f"    class       {file_class};",
        ]

        if location:
            lines.append(f"    location    \"{location}\";")

        lines.append(f"    object      {object_name};")
        lines.append("}")
        lines.append("// * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * * //")

        return '\n'.join(lines)

    def _format_entry(self, key: str, value: Any, indent: int = 0) -> str:
        """Format a dictionary entry"""
        prefix = " " * indent

        if isinstance(value, dict):
            # Nested dictionary
            lines = [f"{prefix}{key}"]
            lines.append(f"{prefix}{{")
            for k, v in value.items():
                lines.append(self._format_entry(k, v, indent + 4))
            lines.append(f"{prefix}}}")
            return '\n'.join(lines)
        elif isinstance(value, list):
            # List value
            return f"{prefix}{key} {' '.join(str(v) for v in value)};"
        else:
            # Simple value
            return f"{prefix}{key} {self._format_value(value)};"

    def _format_boundary_field(self, boundary_field: Dict[str, Dict[str, Any]]) -> str:
        """Format boundaryField section"""
        lines = ["boundaryField", "{"]

        for patch_name, patch_data in boundary_field.items():
            lines.append(f"    {patch_name}")
            lines.append("    {")

            bc_type = patch_data.get("type", "zeroGradient")
            lines.append(f"        type {bc_type};")

            if "value" in patch_data:
                value = patch_data["value"]
                lines.append(f"        value {self._format_field_value(value)};")

            lines.append("    }")

        lines.append("}")
        return '\n'.join(lines)

    def _format_dimensions(self, dims: List[int]) -> str:
        """Format dimension array"""
        if len(dims) != 7:
            dims = [0, 0, 0, 0, 0, 0, 0]
        return f"[{' '.join(str(d) for d in dims)}]"

    def _format_field_value(self, value: Any) -> str:
        """Format a field value"""
        if isinstance(value, str):
            return value
        if isinstance(value, (list, tuple)):
            return f"uniform ({' '.join(str(v) for v in value)})"
        if isinstance(value, (int, float)):
            return f"uniform {value}"
        if isinstance(value, dict):
            # Non-uniform field
            return self._format_non_uniform(value)
        return str(value)

    def _format_non_uniform(self, value: Dict[str, Any]) -> str:
        """Format non-uniform field"""
        # v1: Non-uniform fields are reserved
        # TODO: Implement non-uniform field formatting
        return "uniform 0"

    def _format_value(self, value: Any) -> str:
        """Format a simple value"""
        if isinstance(value, bool):
            return str(value).lower()
        if isinstance(value, str):
            if value.startswith('"') or value.startswith('('):
                return value
            return f'"{value}"'
        return str(value)

    def _parse_value(self, value: str) -> Any:
        """Parse a value string"""
        value = value.strip()

        # Try numeric
        try:
            return int(value)
        except ValueError:
            try:
                return float(value)
            except ValueError:
                pass

        # Try vector
        if value.startswith('(') and value.endswith(')'):
            parts = value[1:-1].split()
            try:
                return [float(p) for p in parts]
            except ValueError:
                pass

        # String
        return value

    def _strip_header_footer(self, content: str) -> str:
        """Remove OpenFOAM header and footer"""
        lines = content.split('\n')
        in_header = False
        result = []

        for line in lines:
            if '// * * *' in line:
                if result:
                    break  # Found footer
                in_header = False
                continue

            if 'FoamFile' in line or '/*-----' in line:
                in_header = True
                continue

            if in_header:
                continue

            result.append(line)

        return '\n'.join(result)

    def _remove_comments(self, content: str) -> str:
        """Remove comments"""
        # Remove single-line comments
        lines = []
        for line in content.split('\n'):
            if '//' in line:
                line = line[:line.index('//')]
            lines.append(line)
        return '\n'.join(lines)


class FoamDictionaryWriter:
    """
    Convenience wrapper for writing OpenFOAM dictionaries.
    """

    def __init__(self):
        self.io = FoamDictionaryIO()

    def write_field(
        self,
        file_path: Path,
        field_name: str,
        field_class: str,
        dimensions: List[int],
        internal_value: Any,
        boundary_data: Dict[str, Dict[str, Any]],
    ) -> None:
        """Write a field file"""
        content = self.io.format_field_file(
            field_name=field_name,
            field_class=field_class,
            dimensions=dimensions,
            internal_field=internal_value,
            boundary_field=boundary_data,
        )
        file_path.write_text(content, encoding='utf-8')

    def write_control_dict(
        self,
        file_path: Path,
        application: str,
        start_time: float,
        end_time: float,
        write_interval: float,
    ) -> None:
        """Write a controlDict file"""
        data = {
            "application": application,
            "startFrom": "latestTime",
            "startTime": start_time,
            "stopAt": "endTime",
            "endTime": end_time,
            "deltaT": 1.0,
            "writeControl": "timeStep",
            "writeInterval": int(write_interval),
            "purgeWrite": 0,
            "writeFormat": "ascii",
            "writePrecision": 6,
            "writeCompression": "off",
            "timeFormat": "general",
            "timePrecision": 6,
            "runTimeModifiable": True,
        }
        self.io.write_dictionary(file_path, data, object_name="controlDict", location="system")
