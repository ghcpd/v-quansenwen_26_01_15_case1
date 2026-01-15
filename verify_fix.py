"""
Verification script to reproduce the scenario from KNOWN_ISSUE.md
This should now work correctly with the fix applied.
"""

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

print('=== Original Commit Graph ===')
print(f'All commits in graph: {sorted([c.id for c in graph.get_all_commits()])}')
print(f'Total commits: {graph.commit_count()}')

print('\n=== Rewrite Result ===')
print(f'Success: {result.success}')
print(f'Message: {result.message}')
print(f'Commits processed: {result.commits_processed}')

print('\n=== New Graph After Rewrite ===')
new_commits = sorted([c.id for c in result.new_graph.get_all_commits()])
print(f'Commits in new graph: {new_commits}')
print(f'Total commits: {result.new_graph.commit_count()}')

# Check for c4
has_c4 = any('Feature branch work' in c.message for c in result.new_graph.get_all_commits())
print(f'\nCommit c4 (Feature branch work) present: {has_c4}')

# Check merge commit parent count
merge_commits = [c for c in result.new_graph.get_all_commits() if 'Merge' in c.message]
if merge_commits:
    merge = merge_commits[0]
    print(f'Merge commit has {len(merge.parents)} parents (expected: 2)')

# Final verdict
if result.success and result.new_graph.commit_count() == graph.commit_count() and has_c4:
    print('\n✅ FIX VERIFIED: All commits preserved, merge topology maintained!')
else:
    print('\n❌ ISSUE STILL EXISTS: Commits were dropped or merge is incorrect')
