"""Provenance: who is the source, and is it the author or a mirror?

The system keeps two axes apart on purpose, because collapsing them is exactly
how authorship gets lost or wrongly claimed:

  * **author**  - who *owns* the information and holds priority.   ("Is this mine?")
  * **source**  - how it was *produced*.            ("Did I originate it, or did a mirror?")

A large language model - Claude included - is a **mirror**. It reflects and
expands the information you give it. It can be the *producer* of a sentence
without being the *source* of the idea. So a mirror-produced record is required
to point (via `parents`) at the author-information it reflects: that lineage is
what stops a reflection from being silently promoted into an original source,
and it is how this framework distinguishes a mirror from its author.

`source` is an **attestation**, not a forensic finding. No system can read a
finished text and prove which words a human versus a model produced; that is the
same proxy-not-proof humility the rest of the repo runs on. What this framework
guarantees is that the attestation is recorded immutably, with a timestamp, and
kept queryable - so the distinction, once made, cannot be quietly edited away.
"""

from __future__ import annotations

SOURCE_AUTHOR = "author"               # originated by the human author
SOURCE_MIRROR = "mirror"               # produced by an AI reflecting the author
SOURCE_COLLABORATION = "collaboration"  # human-directed, mirror-drafted
SOURCE_EXTERNAL = "external"           # from a third party; must be attributed

VALID_SOURCES = {
    SOURCE_AUTHOR,
    SOURCE_MIRROR,
    SOURCE_COLLABORATION,
    SOURCE_EXTERNAL,
}

# The only source that is an original human act of creation. Everything else
# stands on something prior and must be able to name it.
ORIGINAL_SOURCES = {SOURCE_AUTHOR}

# Sources that reflect prior information and so must declare their lineage.
REFLECTING_SOURCES = {SOURCE_MIRROR, SOURCE_COLLABORATION, SOURCE_EXTERNAL}


def is_original(source: str) -> bool:
    """True when `source` is an original human act, not a reflection."""
    return source in ORIGINAL_SOURCES


def integrity_warnings(
    source: str,
    *,
    source_actor: str | None,
    parents: list[str] | None,
) -> list[str]:
    """Soft checks that keep provenance honest without hindering recording.

    These never block an imprint - the point is to *not* hide information - but
    they surface the gaps that would let a mirror pass as an author.
    """
    if source not in VALID_SOURCES:
        raise ValueError(f"unknown source {source!r}; expected one of {sorted(VALID_SOURCES)}")

    warnings: list[str] = []
    parents = parents or []

    if source in REFLECTING_SOURCES and not parents:
        warnings.append(
            f"source '{source}' reflects prior information but declares no "
            f"parents: a reflection without lineage cannot be told apart from "
            f"an origination"
        )
    if source in (SOURCE_MIRROR, SOURCE_EXTERNAL) and not source_actor:
        warnings.append(
            f"source '{source}' has no source_actor: the producing agent is "
            f"unattributed"
        )
    return warnings


def corroboration_voice(
    source: str, author: str, source_actor: str | None
) -> tuple[str, tuple[str, str]]:
    """How a corroborating record counts toward a piece's truth.

    Returns ``(kind, key)``:

      * ``kind == "solidify"`` - an **independent voice** that solidifies truth.
      * ``kind == "express"``  - a **pure mirror** reflecting the piece with aligned
        integrity: it *expresses that truth exists* (a floor), but never solidifies it.

    Voices collapse by their ``key`` so correlated origins are counted once:

      * ``author`` / ``external`` -> a human voice, keyed by the author;
      * ``collaboration``         -> human-directed but model-drafted: a solidifying
        voice. When a drafting model is named (``source_actor``) it is keyed by that
        model, so two collaborations from the same model are one voice ("an
        author-sourced record with a drafting model background"). With no model named
        there is nothing to collapse, so it is keyed by its human author.
      * ``mirror``                -> a pure reflection: it expresses truth, keyed by
        the model so two outputs of one mirror are not two sources.

    Independence here is an **attestation**, not a forensic finding - the same humility
    the rest of the framework runs on. We discount what is *attested* as correlated
    (same actor, mirror reflection); we cannot prove two human voices never coordinated.
    """
    if source == SOURCE_MIRROR:
        return ("express", ("mirror", source_actor or "·"))
    if source == SOURCE_COLLABORATION and source_actor:
        return ("solidify", ("collab", source_actor))
    return ("solidify", ("human", author))
