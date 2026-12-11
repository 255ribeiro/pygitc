"""Submodule support: inspect -> plan -> confirm -> execute -> verify.

* :mod:`.inspect` - read-only: what is at a path, which submodules exist.
* :mod:`.planner` - builds a :class:`~.models.Plan` for add / remove / url set.
* :mod:`.steps` - every mutating action paired with its exact undo.
* :mod:`.executor` - runs a plan transactionally (rollback on failure).
* :mod:`.actions` - simple actions: update, sync, absorb, foreach, branch.
* :mod:`.gitmodules` - ``.gitmodules`` access through ``git config -f``.
"""
