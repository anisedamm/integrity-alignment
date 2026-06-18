"""Tests for the algebra of concept units: the prerequisite lattice and its laws.

Two halves, mirroring the license tests: the structure (closure, the three
operations, and the lattice laws they must obey) and its discipline (a malformed
prerequisite map is surfaced, never silently resolved). Plus a check that the
shipped algebra dataset is itself a sound DAG.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from authorship import (
    Concept,
    ConceptAlgebra,
    from_mapping,
    load_units,
    validate_units,
)

REPO_UNITS = Path(__file__).resolve().parents[1] / "concept_units.json"

# A small diamond: a is the root, b and c rest on it, d rests on both.
DIAMOND = {
    "domain": "test",
    "units": [
        {"id": "a", "name": "A", "requires": []},
        {"id": "b", "name": "B", "requires": ["a"]},
        {"id": "c", "name": "C", "requires": ["a"]},
        {"id": "d", "name": "D", "requires": ["b", "c"]},
    ],
}


def _alg() -> ConceptAlgebra:
    return from_mapping(DIAMOND)


# --- closures and principal concepts --------------------------------------

def test_closure_is_unit_plus_all_prerequisites():
    alg = _alg()
    assert alg.closure("a") == frozenset({"a"})
    assert alg.closure("b") == frozenset({"a", "b"})
    assert alg.closure("d") == frozenset({"a", "b", "c", "d"})


def test_roots_and_leaves():
    alg = _alg()
    assert alg.roots() == ["a"]            # nothing required
    assert alg.leaves() == ["d"]           # nothing requires it


# --- the order (precedes / independent) -----------------------------------

def test_precedes_follows_the_prerequisite_chain():
    alg = _alg()
    assert alg.precedes("a", "d")          # a grounds d, transitively
    assert alg.precedes("b", "d")
    assert not alg.precedes("d", "a")      # not the other way
    assert alg.precedes("a", "a")          # reflexive


def test_independent_concepts_neither_grounds_the_other():
    alg = _alg()
    assert alg.independent("b", "c")       # parallel branches
    assert not alg.independent("a", "b")   # a precedes b


# --- the operations -------------------------------------------------------

def test_combine_is_the_union_of_closures():
    alg = _alg()
    assert (alg.unit("b") | alg.unit("c")).units == frozenset({"a", "b", "c"})


def test_common_is_the_shared_foundation():
    alg = _alg()
    # b and c share only their common root a
    assert (alg.unit("b") & alg.unit("c")).units == frozenset({"a"})


def test_tip_is_the_maximal_units():
    alg = _alg()
    assert (alg.unit("b") | alg.unit("c")).tip == ["b", "c"]   # a is groundwork
    assert alg.unit("d").tip == ["d"]


def test_operations_accept_ids_or_concepts():
    alg = _alg()
    assert alg.combine("b", "c").units == (alg.unit("b") | alg.unit("c")).units
    assert alg.common("b", "c").units == (alg.unit("b") & alg.unit("c")).units


# --- the lattice laws (this is what makes it an algebra) -------------------

def test_join_and_meet_are_commutative():
    alg = _alg()
    b, c = alg.unit("b"), alg.unit("c")
    assert (b | c) == (c | b)
    assert (b & c) == (c & b)


def test_join_and_meet_are_associative():
    alg = _alg()
    b, c, d = alg.unit("b"), alg.unit("c"), alg.unit("d")
    assert ((b | c) | d) == (b | (c | d))
    assert ((b & c) & d) == (b & (c & d))


def test_idempotence_and_absorption():
    alg = _alg()
    b, c = alg.unit("b"), alg.unit("c")
    assert (b | b) == b and (b & b) == b                 # idempotent
    assert (b | (b & c)) == b                            # absorption
    assert (b & (b | c)) == b


def test_order_is_consistent_with_join_and_meet():
    # The defining bridge of a lattice: a <= b  iff  a|b == b  iff  a&b == a.
    alg = _alg()
    a, d = alg.unit("a"), alg.unit("d")
    assert a <= d
    assert (a | d) == d
    assert (a & d) == a


def test_bottom_and_top_are_identities():
    alg = _alg()
    b = alg.unit("b")
    assert (b | alg.bottom) == b           # ⊥ is the join identity
    assert (b & alg.top) == b              # ⊤ is the meet identity
    assert alg.top.units == frozenset({"a", "b", "c", "d"})


# --- learning order (descriptive view) ------------------------------------

def test_learning_order_respects_prerequisites():
    alg = _alg()
    order = alg.unit("d").order
    pos = {uid: i for i, uid in enumerate(order)}
    assert set(order) == {"a", "b", "c", "d"}
    for uid in order:                       # every prerequisite comes first
        for req in alg.units[uid].requires:
            assert pos[req] < pos[uid]


# --- depth: placing the IDEA on the prerequisite scale --------------------

def test_depth_is_the_longest_prerequisite_chain():
    alg = _alg()
    assert alg.depth("a") == 0              # a root rests on nothing
    assert alg.depth("b") == 1             # rests only on the root a
    assert alg.depth("c") == 1
    assert alg.depth("d") == 2             # a -> (b|c) -> d, the longest chain


def test_ranked_is_the_whole_scale_ascending():
    alg = _alg()
    assert alg.ranked() == [("a", 0), ("b", 1), ("c", 1), ("d", 2)]


def test_depth_distinguishes_height_from_closure_size():
    # d rests on 3 units (a, b, c) but is only 2 layers deep - depth != size.
    alg = _alg()
    assert len(alg.unit("d").units) - 1 == 3
    assert alg.depth("d") == 2


def test_depth_of_an_unknown_unit_is_a_clean_keyerror():
    with pytest.raises(KeyError):
        _alg().depth("nope")


def test_repo_dataset_depth_increases_along_the_chain():
    alg = load_units(REPO_UNITS)
    # solving linear equations rests deeper than a bare variable
    assert alg.depth("linear-equation") > alg.depth("variable")
    assert alg.depth(alg.roots()[0]) == 0          # any root sits at the base of the scale


# --- discipline: a malformed map is surfaced, never silently resolved -----

def test_validate_flags_a_dangling_edge():
    issues = validate_units({"units": [{"id": "a", "requires": ["ghost"]}]})
    assert any("dangling" in i for i in issues)


def test_validate_flags_a_cycle():
    issues = validate_units({"units": [
        {"id": "a", "requires": ["b"]},
        {"id": "b", "requires": ["a"]},
    ]})
    assert any("cycle" in i for i in issues)


def test_validate_flags_a_self_loop_and_duplicates():
    assert any("itself" in i for i in validate_units({"units": [{"id": "a", "requires": ["a"]}]}))
    assert any("duplicate" in i for i in validate_units({"units": [{"id": "a"}, {"id": "a"}]}))


def test_a_sound_map_has_no_issues():
    assert validate_units(DIAMOND) == []


def test_building_a_malformed_algebra_raises():
    with pytest.raises(ValueError):
        from_mapping({"units": [
            {"id": "a", "requires": ["b"]},
            {"id": "b", "requires": ["a"]},
        ]})


def test_unknown_unit_is_a_clean_keyerror():
    with pytest.raises(KeyError):
        _alg().unit("nope")


def test_cross_algebra_composition_is_refused():
    a1, a2 = _alg(), _alg()
    with pytest.raises(ValueError):
        _ = a1.unit("b") | a2.unit("c")


# --- the shipped algebra dataset ------------------------------------------

def test_repo_concept_units_are_a_sound_dag():
    raw = json.loads(REPO_UNITS.read_text())
    assert validate_units(raw) == []                    # no cycles, no dangling
    alg = load_units(REPO_UNITS)
    assert alg.domain == "algebra"
    assert "linear-equation" in alg.units


def test_repo_dataset_composes_as_expected():
    alg = load_units(REPO_UNITS)
    # solving quadratics by factoring rests on solving linear equations
    assert alg.precedes("linear-equation", "quadratic-factoring")
    # the shared foundation of the quadratic formula and systems is linear equations
    assert (alg.unit("quadratic-formula") & alg.unit("system-linear")).tip == ["linear-equation"]
    # two side-branches with no dependence between them
    assert alg.independent("fraction", "coordinate-plane")
