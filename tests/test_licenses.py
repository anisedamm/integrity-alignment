"""Tests for the license lattice used in derivation."""

from __future__ import annotations

import pytest

from integrity_pipeline import compose_license


def test_no_parents_defaults_proprietary_or_requested():
    assert compose_license([]) == "proprietary"
    assert compose_license([], requested="CC-BY-4.0") == "CC-BY-4.0"


def test_inherits_strictest_parent_license():
    assert compose_license(["CC-BY-4.0", "proprietary"]) == "proprietary"
    assert compose_license(["CC-BY-4.0", "CC-BY-4.0"]) == "CC-BY-4.0"


def test_cannot_relicense_more_permissively():
    with pytest.raises(ValueError, match="more permissive"):
        compose_license(["proprietary"], requested="CC-BY-4.0")
    # equal or more restrictive than the strictest parent is fine
    assert compose_license(["CC-BY-4.0"], requested="proprietary") == "proprietary"


def test_share_alike_forces_same_license():
    assert compose_license(["CC-BY-SA-4.0"]) == "CC-BY-SA-4.0"
    with pytest.raises(ValueError, match="share-alike"):
        compose_license(["CC-BY-SA-4.0"], requested="proprietary")


def test_unknown_license_is_treated_as_most_restrictive():
    # An unknown parent license must not be silently relaxed.
    with pytest.raises(ValueError):
        compose_license(["weird-license"], requested="CC-BY-4.0")
    assert compose_license(["weird-license"]) == "weird-license"


def test_conflicting_unknown_licenses_are_refused_not_picked_by_order():
    with pytest.raises(ValueError, match="conflicting"):
        compose_license(["weird-a", "weird-b"])
