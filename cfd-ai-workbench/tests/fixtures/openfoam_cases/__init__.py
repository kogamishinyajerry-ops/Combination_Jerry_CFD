"""OpenFOAM Case Fixtures for Testing

P2-M3A: Provides minimal case fixtures for happy path regression testing.
"""

from .minimal_external_flow import (
    create_minimal_external_flow_case,
    get_minimal_external_flow_template,
    MINIMAL_EXTERNAL_FLOW_TEMPLATE,
)

__all__ = [
    "create_minimal_external_flow_case",
    "get_minimal_external_flow_template",
    "MINIMAL_EXTERNAL_FLOW_TEMPLATE",
]
