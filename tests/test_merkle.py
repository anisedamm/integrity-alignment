"""Tests for Merkle aggregation (one anchor proves many works)."""

from __future__ import annotations

import pytest

from integrity_pipeline.merkle import merkle_root, inclusion_proof, verify_inclusion


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5, 8, 9])
def test_every_leaf_has_a_valid_inclusion_proof(n):
    leaves = [f"leaf-{i}" for i in range(n)]
    root = merkle_root(leaves)
    for i in range(n):
        proof = inclusion_proof(leaves, i)
        assert verify_inclusion(leaves[i], proof, root)


def test_wrong_leaf_fails_inclusion():
    leaves = [f"leaf-{i}" for i in range(5)]
    root = merkle_root(leaves)
    proof = inclusion_proof(leaves, 2)
    assert not verify_inclusion("leaf-NOT-2", proof, root)


def test_tampered_root_fails():
    leaves = ["a", "b", "c", "d"]
    proof = inclusion_proof(leaves, 1)
    assert not verify_inclusion("b", proof, "deadbeef")


def test_root_is_order_sensitive():
    assert merkle_root(["a", "b", "c"]) != merkle_root(["c", "b", "a"])


def test_root_changes_if_any_leaf_changes():
    base = merkle_root(["a", "b", "c", "d"])
    assert base != merkle_root(["a", "b", "c", "D"])
