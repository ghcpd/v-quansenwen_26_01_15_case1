# Solution Report: Fix for Non-Linear DAG Rewrite Bug

## Root Cause Analysis

### The Bug

The interactive history rewriter was silently dropping commits when processing non-linear commit graphs (DAGs) containing branches and merge commits. In the reproduction case, commit `c4` (Feature branch work) was lost during rewriting, even though all commits were marked as `PICK`.

### Why It Happened

The bug was caused by two related issues in the rewriter logic:

1. **Linear Traversal Instead of DAG Traversal**
   - The `_get_linear_commit_order()` method only followed the **first parent** of each commit
   - It traversed: c5 → c3 → c2 → c1, completely missing c4 which was the second parent of c5
   - This meant commits on non-first-parent branches were never discovered or processed

2. **Incorrect Parent Mapping**
   - The `_map_parents()` method assumed a linear history and only used `previous_new_commit`
   - It did not attempt to map multiple parents for merge commits
   - Even if commits were discovered, merge topology would not be preserved

### Code Before Fix

```python
def _get_linear_commit_order(self) -> List[str]:
    # Only followed first parent chain
    chain = []
    current = head
    while current:
        chain.append(current)
        commit = self._original_graph.get_commit(current)
        if commit and commit.parents:
            current = commit.parents[0]  # ❌ Only first parent!
        else:
            current = None
    chain.reverse()
    return chain

def _map_parents(self, original_commit: Commit, previous_new: Optional[Commit]) -> List[str]:
    if previous_new is None:
        return []
    return [previous_new.id]  # ❌ Only one parent!
```

## The Solution

### Changes Made

#### 1. Implemented Full DAG Traversal with Topological Sort

Replaced `_get_linear_commit_order()` with a proper topological sort algorithm (Kahn's algorithm):

```python
def _get_linear_commit_order(self) -> List[str]:
    """
    Returns commits in topological order for rewriting.
    Traverses ALL commits reachable from HEAD, not just first-parent chain.
    Uses topological sort to ensure parents are processed before children.
    """
    # Step 1: Discover all reachable commits using DFS
    reachable = set()
    stack = [head]
    while stack:
        current = stack.pop()
        if current in reachable:
            continue
        reachable.add(current)
        commit = self._original_graph.get_commit(current)
        if commit:
            for parent_id in commit.parents:  # ✅ ALL parents
                if parent_id not in reachable:
                    stack.append(parent_id)
    
    # Step 2: Topological sort using Kahn's algorithm
    in_degree = {cid: 0 for cid in reachable}
    for commit_id in reachable:
        commit = self._original_graph.get_commit(commit_id)
        if commit:
            for parent_id in commit.parents:
                if parent_id in reachable:
                    in_degree[commit_id] += 1
    
    queue = [cid for cid in reachable if in_degree[cid] == 0]
    result = []
    
    while queue:
        queue.sort()  # Deterministic ordering
        current = queue.pop(0)
        result.append(current)
        
        children = self._original_graph.get_children(current)
        for child_id in children:
            if child_id in reachable:
                in_degree[child_id] -= 1
                if in_degree[child_id] == 0:
                    queue.append(child_id)
    
    return result
```

**Key improvements:**
- Discovers **all commits reachable from HEAD**, exploring all parent edges
- Uses topological sort to ensure correct processing order (parents before children)
- Guarantees that no commits are missed in branching structures

#### 2. Fixed Parent Mapping for Merge Commits

Updated `_map_parents()` to correctly handle multiple parents:

```python
def _map_parents(self, original_commit: Commit, previous_new: Optional[Commit]) -> List[str]:
    """
    Maps original parent references to new commit references.
    Handles merge commits by mapping all parents that have been processed.
    """
    new_parents = []
    
    # Map all parents that have been processed
    for parent_id in original_commit.parents:  # ✅ ALL parents
        if parent_id in self._commit_mapping:
            new_parent_id = self._commit_mapping[parent_id]
            new_parents.append(new_parent_id)
    
    # Fallback: if no parents mapped, use previous commit
    if not new_parents and previous_new is not None:
        new_parents = [previous_new.id]
    
    return new_parents
```

**Key improvements:**
- Maps **all parents** of a commit, not just the previous one
- Uses `_commit_mapping` to track which original commits map to which new commits
- Preserves merge topology by maintaining multiple parent references

### State Machine Coherence

The state machine remains coherent:
- No changes to state transitions were needed
- States still flow: INITIALIZED → PLANNING → EXECUTING → COMMITTING → COMPLETED
- The fix operates within the existing EXECUTING/COMMITTING phases
- All commits are now properly discovered and processed, so completion accurately reflects finished work

## Testing

### New Tests Added

Added comprehensive test class `TestNonLinearDAGRewrite` with:

1. **test_merge_commit_preservation**: Verifies merge commits have correct parent count (2)
2. **test_pick_all_commits_in_dag**: Confirms all 5 commits preserved when picking all
3. **test_drop_branch_commit**: Tests dropping a branch commit updates merge parent count
4. **test_complex_dag_with_multiple_merges**: Tests a 7-commit DAG with multiple branches
5. **test_three_way_merge**: Tests octopus merge with 3 parents

### Verification

All existing tests continue to pass, confirming no regressions in linear history handling.

## Impact

### Before Fix
```
Original commits: 5
New commits: 4  ❌
Commit c4 silently dropped!
```

### After Fix
```
Original commits: 5
New commits: 5  ✅
All commits preserved!
Merge commit has 2 parents ✅
```

## Summary

The fix transforms the rewriter from a **linear-only** tool to a **full DAG rewriter** by:

1. Discovering all reachable commits (not just first-parent chain)
2. Using topological sort for correct processing order
3. Mapping all parent references for merge commits

This ensures:
- ✅ No commits are silently dropped
- ✅ Merge topology is preserved
- ✅ Works with branches, merges, and octopus merges
- ✅ Backward compatible with existing linear history workflows
