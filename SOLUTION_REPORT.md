# Solution Report

## Root Cause

- **Traversal bug**: The rewriter only followed the **first-parent chain** (`_get_linear_commit_order`) from `HEAD`, so commits on side branches (e.g., merge parents) were **never visited** and silently dropped.
- **Parent mapping bug**: `_map_parents` used only the immediate `previous_new` commit, so **merge commits with multiple parents** could not preserve all parent links even if they were traversed.
- **Lack of completeness check**: The state machine marked the rewrite as `COMPLETED` even when **not all reachable commits** were processed, hiding the data loss.

## Changes Made

1. **DAG-aware traversal**
   - Added `CommitGraph.topological_order_from_head()` and `get_reachable_from_head()` to traverse **all commits reachable from `HEAD`** via parents.
   - Rewriter now processes commits in a **deterministic topological order** (parents precede children), preserving merge topology.

2. **Correct parent mapping for merges**
   - `_map_parents` now maps **each original parent** to its rewritten counterpart using `_commit_mapping`, retaining **all merge parents** when kept.

3. **Completeness enforcement**
   - After execution, the rewriter verifies that **`processed_commits == reachable_commits`**. If not, it aborts with a clear message, preventing silent drops.

4. **Tests & docs**
   - Added merge DAG tests ensuring pick-all preserves commit count and merge parents.
   - Updated README with DAG traversal behavior and a merge verification snippet.

## Key Files Touched

- `src/commit.py`: Added reachable-set and topological traversal helpers.
- `src/rewriter.py`: Switched to DAG traversal, fixed parent mapping, added completeness check, ensured head mapping.
- `tests/test_rewrite.py`: Added merge DAG and topological order tests.
- `README.md`: Documented DAG-aware traversal and verification steps.
