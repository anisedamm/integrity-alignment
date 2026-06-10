"""Merkle aggregation - one anchor proves many works, each with an inclusion proof.

Instead of anchoring every attestation separately, the ledger's entries are the
leaves of a Merkle tree; anchoring only the **root** fixes the whole set at once,
and each work carries a compact **inclusion proof** (an audit path of sibling
hashes) that lets a verifier re-derive the root from that one leaf.

Domain-separated (RFC 6962 style): leaves and internal nodes are hashed with
distinct one-byte prefixes, so a leaf can never be reinterpreted as an internal
node (a second-preimage defense). An odd node is *promoted* unchanged to the next
level (not duplicated), avoiding the known duplicate-leaf ambiguity. Pure stdlib.
"""

from __future__ import annotations

import hashlib

_LEAF = b"\x00"
_NODE = b"\x01"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def leaf_hash(value: str) -> str:
    """The Merkle leaf hash of a (string) value, domain-tagged as a leaf."""
    return _sha(_LEAF + value.encode("utf-8"))


def _node(left: str, right: str) -> str:
    return _sha(_NODE + bytes.fromhex(left) + bytes.fromhex(right))


def _level_up(level: list[str]) -> list[str]:
    nxt: list[str] = []
    for i in range(0, len(level), 2):
        if i + 1 < len(level):
            nxt.append(_node(level[i], level[i + 1]))
        else:
            nxt.append(level[i])  # promote an odd node unchanged
    return nxt


def merkle_root(leaves: list[str]) -> str:
    """The Merkle root over `leaves` (the empty tree has a fixed sentinel root)."""
    if not leaves:
        return _sha(_LEAF)
    level = [leaf_hash(v) for v in leaves]
    while len(level) > 1:
        level = _level_up(level)
    return level[0]


def inclusion_proof(leaves: list[str], index: int) -> list[dict]:
    """The audit path for `leaves[index]`: sibling hashes from leaf to root.

    Each step is {"side": "L"|"R", "hash": ...} - the side the sibling sits on.
    A level where the node was promoted (no sibling) contributes no step.
    """
    if not (0 <= index < len(leaves)):
        raise IndexError(index)
    level = [leaf_hash(v) for v in leaves]
    idx = index
    proof: list[dict] = []
    while len(level) > 1:
        if idx % 2 == 0:
            if idx + 1 < len(level):
                proof.append({"side": "R", "hash": level[idx + 1]})
        else:
            proof.append({"side": "L", "hash": level[idx - 1]})
        idx //= 2
        level = _level_up(level)
    return proof


def verify_inclusion(leaf_value: str, proof: list[dict], root: str) -> bool:
    """True iff `proof` reconstructs `root` from the leaf - the standalone check."""
    h = leaf_hash(leaf_value)
    for step in proof:
        if step["side"] == "R":
            h = _node(h, step["hash"])
        elif step["side"] == "L":
            h = _node(step["hash"], h)
        else:
            return False
    return h == root
