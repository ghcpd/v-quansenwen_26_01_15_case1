# Solution Report: Fix for Non-Linear History Rewrite Bug

## Summary

Fixed the interactive history rewriter to correctly handle non-linear commit graphs (DAGs), including merge commits with multiple parents. The rewriter now preserves all commits reachable from HEAD and maintains merge topology.

## Why the Bug Happened

The root cause was in **two methods** in `src/rewriter.py`:

### 1. `_get_linear_commit_order()` - First-Parent Only Traversal

The original implementation only followed the **first parent** of each commit:

```python
# Original buggy code
while current:
    chain.append(current)
    commit = self._original_graph.get_commit(current)
    if commit and commit.parents:
        # Follow only the first parent  <-- BUG: ignores other parents!
        current = commit.parents[0]
    else:
        current = None
```

In a DAG like:
```
    c2
   / \
  c3   c4
   \   /
    c5
```

Starting from `c5` and following first-parent only: `c5 → c3 → c2 → c1`. The commit `c4` is **never visited**.

### 2. `_map_parents()` - Single Parent Mapping

The original `_map_parents` method ignored the original commit's actual parents and only used the "previous" commit in the linear chain:

```python
# Original buggy code
def _map_parents(self, original_commit: Commit, previous_new: Optional[Commit]) -> List[str]:
    if previous_new is None:
        return []
    return [previous_new.id]  # <-- BUG: ignores actual parents!
```

This meant merge commits (with 2+ parents) would only get one parent in the rewritten graph.

## What Was Changed

### 1. Replaced `_get_linear_commit_order()` with `_get_topological_commit_order()`

The new method:

1. **Collects ALL reachable commits** from HEAD by traversing ALL parent pointers (not just first-parent)
2. **Performs topological sort** using Kahn's algorithm, ensuring parents are processed before children
3. Returns commits in an order suitable for rewriting

```python
def _get_topological_commit_order(self) -> List[str]:
    # BFS to collect all reachable commits
    # Then Kahn's algorithm for topological sort
```

### 2. Replaced `_map_parents()` with `_map_all_parents()`

The new method maps ALL of an original commit's parents to their rewritten counterparts:

```python
def _map_all_parents(self, original_commit: Commit) -> List[str]:
    new_parents = []
    for parent_id in original_commit.parents:
        if parent_id in self._commit_mapping:
            new_parents.append(self._commit_mapping[parent_id])
    return new_parents
```

This preserves merge topology: if an original commit had 2 parents, the rewritten commit will also have 2 parents (unless one was dropped).

### 3. Updated Execute Loop

- Removed the `previous_new_commit` tracking variable (no longer needed)
- Updated PICK and REWORD actions to use `_map_all_parents()`
- Updated HEAD setting to look up the rewritten HEAD via `_commit_mapping`

## Files Changed

| File | Changes |
|------|---------|
| `src/rewriter.py` | Fixed traversal and parent mapping logic |
| `tests/test_rewrite.py` | Added `TestNonLinearDAGRewrite` test class with 7 new tests |
| `README.md` | Added "How Rewrite Traversal Works" and "How to Verify" sections |

## Tests Added

- `test_pick_all_preserves_commit_count` - Verifies all 5 commits are preserved
- `test_merge_commit_has_two_parents` - Verifies merge commit has both parents
- `test_drop_branch_commit` - Verifies dropping a branch commit works correctly
- `test_reword_branch_commit` - Verifies rewording on branches works
- `test_all_branch_commits_reachable` - Verifies both branches are in result
- `test_octopus_merge` - Verifies 3+ parent merges work correctly

## Verification

Run all tests:
```bash
python -m unittest discover tests/ -v
```

All tests pass, including the new DAG/merge tests and existing linear history tests (no regressions).
