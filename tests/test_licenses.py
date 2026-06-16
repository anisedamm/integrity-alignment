"""Tests for the rights axis: the license lattice and its enforcement on derive."""

from __future__ import annotations

import pytest

from authorship import (
    Imprinter,
    Ledger,
    at_least_as_restrictive,
    compose_license,
    is_known,
    normalize_license,
)

TEXT = "an original idea about proxies and integrity, by the author"


def _imprinter(tmp_path) -> Imprinter:
    return Imprinter(Ledger(tmp_path / "ledger.jsonl"))


# --- The lattice ----------------------------------------------------------

def test_normalize_and_known():
    assert normalize_license(" mit ") == "MIT"
    assert is_known("CC-BY")
    assert not is_known("WTFPL-9000")


def test_restrictiveness_ordering():
    assert at_least_as_restrictive("proprietary", "MIT")
    assert not at_least_as_restrictive("MIT", "proprietary")
    assert at_least_as_restrictive("MIT", "MIT")


def test_compose_picks_the_strictest():
    assert compose_license(["MIT", "CC-BY-NC"]) == "CC-BY-NC"


def test_compose_treats_unknown_as_most_restrictive():
    assert compose_license(["MIT", "WTFPL-9000"]) == "WTFPL-9000"


def test_compose_share_alike_propagates():
    assert compose_license(["MIT", "CC-BY-SA"]) == "CC-BY-SA"


def test_compose_conflicting_share_alike_raises():
    with pytest.raises(ValueError):
        compose_license(["GPL-3.0", "CC-BY-SA"])


def test_compose_none_when_no_license():
    assert compose_license([None, ""]) is None


# --- Enforcement on derive ------------------------------------------------

def _seed(imp, license):
    imp.imprint(text=TEXT, author="anise.damm", title="Parent",
                artifact_id="parent", license=license)


def test_derive_composes_license_from_parent(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp, "CC-BY-NC")
    r = imp.derive(text=TEXT + " extended", author="anise.damm", title="Child",
                   artifact_id="child", parents=["parent"])
    assert r.record.license == "CC-BY-NC"


def test_derive_may_tighten_but_not_relax(tmp_path):
    imp = _imprinter(tmp_path)
    _seed(imp, "CC-BY-NC")
    # tightening is allowed
    r = imp.derive(text=TEXT + " a", author="a", title="c1", artifact_id="c1",
                   parents=["parent"], license="proprietary")
    assert r.record.license == "PROPRIETARY"
    # relaxing is refused
    with pytest.raises(ValueError):
        imp.derive(text=TEXT + " b", author="a", title="c2", artifact_id="c2",
                   parents=["parent"], license="MIT")


def test_imprint_records_license(tmp_path):
    imp = _imprinter(tmp_path)
    imp.imprint(text=TEXT, author="a", title="t", artifact_id="t", license="cc-by")
    assert imp.ledger.records[0].license == "CC-BY"
