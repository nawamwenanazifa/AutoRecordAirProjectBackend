"""core/access — the station's access rights, defined once on the backend.

``capabilities`` lists every action the API gates, with the roles that
get it by default. ``resolver`` works out what a user may do from those
defaults plus the overrides an administrator saved in Settings.
"""
from core.access.capabilities import CAPABILITIES, CAPABILITY_CODES, get_capability
from core.access.resolver import (
    bump_access_version,
    effective_capabilities,
    role_capabilities,
    user_has_capability,
)

__all__ = [
    "CAPABILITIES",
    "CAPABILITY_CODES",
    "bump_access_version",
    "effective_capabilities",
    "get_capability",
    "role_capabilities",
    "user_has_capability",
]
