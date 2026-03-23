"""Writers Module - OpenFOAM file writers"""

from .base import BaseWriter, FieldFileSpec, WriterCapability
from .field_writer import FieldWriter, VelocityFieldWriter, PressureFieldWriter, TurbulenceFieldWriter
from .fields import FieldsWriter, VelocityFieldWriter as VelocityField, PressureFieldWriter as PressureField, TurbulenceFieldsWriter
from .system_writer import SystemWriter, ControlDictWriter, FvSchemesWriter, FvSolutionWriter
from .constant_writer import ConstantWriter, TransportPropertiesWriter, TurbulencePropertiesWriter
from .transport import TransportPropertiesWriter as TransportWriter, CrossPowerLawTransportWriter, BirdCarreauTransportWriter
from .turbulence import TurbulencePropertiesWriter as TurbulenceWriter, RASPropertiesWriter, TurbulenceCoefficientsWriter
from .fv_schemes import FvSchemesWriter as FvSchemes, LimitedFvSchemesWriter, UpwindFvSchemesWriter
from .fv_solution import FvSolutionWriter as FvSolution, PisoFvSolutionWriter, AggressiveFvSolutionWriter, ConservativeFvSolutionWriter
from .control_dict import ControlDictWriter as ControlDict, TransientControlDictWriter, DecomposeParWriter as DecomposePar, SetFieldsDictWriter
from .decompose_par import DecomposeParWriter, DecomposeParWriterWithCoefficients, PtScotchDecomposeWriter, MetisDecomposeWriter

__all__ = [
    # Base
    "BaseWriter",
    "FieldFileSpec",
    "WriterCapability",
    # Fields (original)
    "FieldWriter",
    "VelocityFieldWriter",
    "PressureFieldWriter",
    "TurbulenceFieldWriter",
    # Fields (modular)
    "FieldsWriter",
    "VelocityField",
    "PressureField",
    "TurbulenceFieldsWriter",
    # System (original)
    "SystemWriter",
    "ControlDictWriter",
    "FvSchemesWriter",
    "FvSolutionWriter",
    # Constant (original)
    "ConstantWriter",
    "TransportPropertiesWriter",
    "TurbulencePropertiesWriter",
    # Transport (modular)
    "TransportWriter",
    "CrossPowerLawTransportWriter",
    "BirdCarreauTransportWriter",
    # Turbulence (modular)
    "TurbulenceWriter",
    "RASPropertiesWriter",
    "TurbulenceCoefficientsWriter",
    # FvSchemes (modular)
    "FvSchemes",
    "LimitedFvSchemesWriter",
    "UpwindFvSchemesWriter",
    # FvSolution (modular)
    "FvSolution",
    "PisoFvSolutionWriter",
    "AggressiveFvSolutionWriter",
    "ConservativeFvSolutionWriter",
    # ControlDict (modular)
    "ControlDict",
    "TransientControlDictWriter",
    "DecomposePar",
    "SetFieldsDictWriter",
    # DecomposePar (modular)
    "DecomposeParWriter",
    "DecomposeParWriterWithCoefficients",
    "PtScotchDecomposeWriter",
    "MetisDecomposeWriter",
]
