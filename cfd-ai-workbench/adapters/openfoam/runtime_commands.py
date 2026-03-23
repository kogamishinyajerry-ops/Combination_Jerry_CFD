"""OpenFOAM Runtime Commands - Command builders for OpenFOAM tools"""

from __future__ import annotations

from typing import List, Optional, Dict, Any


class OpenFOAMCommands:
    """Builder for OpenFOAM command execution strings"""

    def __init__(self, foam_inst_dir: str = "/usr/share/openfoam"):
        self.foam_inst_dir = foam_inst_dir

    def build_checkmesh_command(
        self,
        case_dir: str,
        additional_args: Optional[List[str]] = None,
    ) -> List[str]:
        """Build checkMesh command"""
        cmd = [
            "checkMesh",
        ]
        if additional_args:
            cmd.extend(additional_args)
        return cmd

    def build_solver_command(
        self,
        solver_name: str,
        case_dir:        str,
        additional_args: Optional[List[str]] = None,
    ) -> List[str]:
        """Build solver command"""
        cmd = [solver_name]
        if additional_args:
            cmd.extend(additional_args)
        return cmd

    def build_decompose_command(
        self,
        n_processors: int,
        case_dir: str,
        method: str = "scotch",
    ) -> List[str]:
        """Build decomposePar command"""
        return [
            "decomposePar",
            f"-np {n_processors}",
            f"-method {method}",
        ]

    def build_reconstruct_command(self) -> List[str]:
        """Build reconstructPar command"""
        return ["reconstructPar"]
