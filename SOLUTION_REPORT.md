# Solution Report

## Why the bug happened
- The rewriter only traversed the first-parent linear chain, so commits on side branches and merge parents were never processed.
- Parent mapping assumed a single previous commit, causing merge parents to collapse to one parent and letting dropped commits sever links without warning.

## What changed
- Traverse all commits reachable from `HEAD` in topological order, ensuring merge parents are processed before their children.
- Map parents using rewrite mappings for **all** original parents and propagate redirect parents for dropped/squashed commits so descendants stay connected.
- Preserve merge topology during rewrite and set the new `HEAD` to the rewritten equivalent of the original `HEAD`.
- Added DAG rewrite tests covering branching + merge cases and updated README with traversal notes and verification steps.
