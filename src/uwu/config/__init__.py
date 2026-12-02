"""Configuration package for uwu."""

from uwu.config.profiles import (
    get_active_profiles,
    list_available_hardware,
    list_available_modes,
    load_hardware_profile,
    load_mode_profile,
    set_active_profiles,
    validate_profile,
)

__all__ = [
    "get_active_profiles",
    "list_available_hardware",
    "list_available_modes",
    "load_hardware_profile",
    "load_mode_profile",
    "set_active_profiles",
    "validate_profile",
]
