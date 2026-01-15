# Known Issue: Commits Silently Dropped During Rewrite of Non-Linear History

## Summary

The interactive rewriter silently drops commits when the commit graph contains branches or merge commits. The operation reports success but produces an incomplete history.

## Reproduction

```python
from src.commit import Commit, CommitGraph
from src.rewriter import RewriteAction, RewriteInstruction, interactive_rewrite

# Build a commit graph with a branch and merge (non-linear DAG)
#
#     c1 (root)
#     |
#     c2 (main branch)
#    / \
#   c3   c4 (feature branch)
#    \   /
#     c5 (merge commit with TWO parents: c3 and c4)
#

graph = CommitGraph()

c1 = Commit(id='c1', message='Initial commit', parents=[], content={'file.txt': 'v1'})
c2 = Commit(id='c2', message='Add base feature', parents=['c1'], content={'file.txt': 'v2'})
c3 = Commit(id='c3', message='Main branch work', parents=['c2'], content={'main.txt': 'main'})
c4 = Commit(id='c4', message='Feature branch work', parents=['c2'], content={'feature.txt': 'feature'})
c5 = Commit(id='c5', message='Merge feature into main', parents=['c3', 'c4'], content={'merged.txt': 'merged'})

graph.add_commit(c1)
graph.add_commit(c2)
graph.add_commit(c3)
graph.add_commit(c4)
graph.add_commit(c5)
graph.head = 'c5'

# Try to rewrite - pick all commits
instructions = [
    RewriteInstruction(RewriteAction.PICK, 'c1'),
    RewriteInstruction(RewriteAction.PICK, 'c2'),
    RewriteInstruction(RewriteAction.PICK, 'c3'),
    RewriteInstruction(RewriteAction.PICK, 'c4'),
    RewriteInstruction(RewriteAction.PICK, 'c5'),
]

result = interactive_rewrite(graph, instructions)

print(f'Success: {result.success}')  # True
print(f'Original commits: {graph.commit_count()}')  # 5
print(f'New commits: {result.new_graph.commit_count()}')  # 4 (c4 is missing!)
```

## Expected Behavior

All 5 commits should be preserved in the new graph when all are marked as PICK.

## Actual Behavior

```
=== Original Commit Graph ===
All commits in graph: ['c1', 'c2', 'c3', 'c4', 'c5']
Total commits: 5

=== Rewrite Result ===
Success: True
Message: Rewrite completed successfully
Commits processed: 4

=== New Graph After Rewrite ===
Commits in new graph: ['new-c1', 'new-c2', 'new-c3', 'new-c5']
Total commits: 4

Commit c4 (Feature branch work) was SILENTLY DROPPED!
```

## Impact

- Data loss: Commits on non-first-parent branches are silently dropped
- No error or warning is raised
- The operation reports success despite incomplete results
- Affects any history with branches, merges, or multiple parents

## Affected Scenarios

1. Merge commits (multiple parents)
2. Feature branches merged into main
3. Any non-linear DAG structure
4. Octopus merges (more than 2 parents)
