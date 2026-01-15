# Mini VCS - Simplified Version Control System

A minimal version control system implementation for educational purposes, demonstrating commit history management and interactive rewriting.

## Overview

Mini VCS provides a simplified model of version control with support for:

- Creating and managing commits
- Building commit histories
- Interactive history rewriting (pick, squash, drop, reword)
- Branch management and merging

## Project Structure

```
.
├── src/
│   ├── __init__.py          # Package exports
│   ├── commit.py             # Commit and DAG representation
│   ├── repository.py         # Repository utilities
│   └── rewriter.py           # Interactive rewrite logic
├── tests/
│   ├── __init__.py
│   └── test_rewrite.py       # Unit tests
└── README.md
```

## Installation

No external dependencies required. Simply clone the repository and run:

```bash
python -m pytest tests/
```

Or run tests directly:

```bash
python tests/test_rewrite.py
```

## Usage

### Creating a Repository

```python
from src import Repository

repo = Repository("my-project")

# Create commits
repo.create_commit("c1", "Initial commit", parents=[])
repo.create_commit("c2", "Add feature")
repo.create_commit("c3", "Fix issue")

# View history
for commit in repo.get_history():
    print(f"{commit.id}: {commit.message}")
```

### Building a Quick Linear History

```python
from src import build_linear_history

repo = build_linear_history([
    "Initial commit",
    "Add user authentication",
    "Implement dashboard",
    "Fix login bug"
])
```

### Interactive Rewriting

The rewriter allows you to modify commit history through a series of actions:

```python
from src import (
    CommitGraph,
    Commit,
    RewriteAction,
    RewriteInstruction,
    interactive_rewrite
)

# Build a commit graph
graph = CommitGraph()
graph.add_commit(Commit(id="c1", message="Initial", parents=[]))
graph.add_commit(Commit(id="c2", message="WIP", parents=["c1"]))
graph.add_commit(Commit(id="c3", message="Feature complete", parents=["c2"]))
graph.head = "c3"

# Define rewrite instructions
instructions = [
    RewriteInstruction(RewriteAction.PICK, "c1"),
    RewriteInstruction(RewriteAction.DROP, "c2"),  # Remove WIP commit
    RewriteInstruction(RewriteAction.PICK, "c3"),
]

# Execute the rewrite
result = interactive_rewrite(graph, instructions)

if result.success:
    print(f"Rewrite successful! Processed {result.commits_processed} commits")
```

### Rewrite Actions

| Action | Description |
|--------|-------------|
| `PICK` | Keep the commit unchanged |
| `DROP` | Remove the commit from history |
| `SQUASH` | Combine with the previous commit |
| `REWORD` | Change the commit message |

### Using the State Machine

The rewriter operates as a state machine with the following states:

- `INITIALIZED` - Ready to accept a plan
- `PLANNING` - Validating the rewrite plan
- `EXECUTING` - Processing commits
- `COMMITTING` - Creating new commits
- `COMPLETED` - Rewrite finished successfully
- `ABORTED` - Rewrite was cancelled or failed

```python
from src import HistoryRewriter, RewriteInstruction, RewriteAction

rewriter = HistoryRewriter(graph)

# Plan the rewrite
if rewriter.plan(instructions):
    # Execute
    result = rewriter.execute()
    
    if result.success:
        new_graph = result.new_graph
else:
    print("Planning failed")
```

### Branching and Merging

```python
from src import Repository

repo = Repository()

# Create initial history on main
repo.create_commit("c1", "Initial", parents=[])
repo.create_commit("c2", "Main work")

# Create and switch to a feature branch
repo.switch_branch("feature", create=True)
repo.create_commit("c3", "Feature work")

# Switch back to main
repo.switch_branch("main")
repo.create_commit("c4", "More main work")

# Merge the feature branch
merge_commit = repo.merge_branch("feature")
print(f"Created merge: {merge_commit.id}")
```

## Concepts

### Commits

A commit represents a snapshot of the project at a point in time:

- **id**: Unique identifier
- **message**: Description of changes
- **parents**: References to parent commits (supports multiple for merges)
- **content**: File contents as key-value pairs

### Commit Graph (DAG)

Commits form a Directed Acyclic Graph where:

- Each commit points to its parent(s)
- The graph has one or more root commits (no parents)
- HEAD points to the current commit

### Rewrite Plans

A rewrite plan is a sequence of instructions applied to commits in topological order. The rewriter processes each commit according to its instruction and builds a new history.

### How Rewrite Traversal Works

The rewriter uses **topological sort** to process commits in the correct order:

1. **Discovery Phase**: Starting from HEAD, the rewriter discovers all reachable commits using depth-first traversal, exploring all parent relationships (not just the first parent).

2. **Topological Sort**: All discovered commits are sorted using Kahn's algorithm to ensure that parent commits are always processed before their children.

3. **Commit Processing**: Each commit is processed according to its rewrite instruction (PICK, DROP, SQUASH, REWORD), creating new commits with properly mapped parent references.

4. **Parent Mapping**: For merge commits with multiple parents, all parent references are mapped to their rewritten equivalents, preserving the merge topology in the new graph.

This approach ensures that:
- **All commits reachable from HEAD are processed** (not just first-parent chain)
- **Merge commits maintain correct parent relationships** in the rewritten history
- **Branch topology is preserved** when picking all commits
- **No commits are silently dropped** unless explicitly instructed via DROP

## How to Verify the Fix

### Run All Tests

```bash
# Run all unit tests
python -m unittest discover tests/ -v
```

All tests should pass, including the new DAG merge tests.

### Verify Merge Scenario

Run this snippet to verify that merge commits are correctly preserved:

```python
from src.commit import Commit, CommitGraph
from src.rewriter import RewriteAction, RewriteInstruction, interactive_rewrite

# Build a commit graph with a branch and merge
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

# Pick all commits
instructions = [
    RewriteInstruction(RewriteAction.PICK, 'c1'),
    RewriteInstruction(RewriteAction.PICK, 'c2'),
    RewriteInstruction(RewriteAction.PICK, 'c3'),
    RewriteInstruction(RewriteAction.PICK, 'c4'),
    RewriteInstruction(RewriteAction.PICK, 'c5'),
]

result = interactive_rewrite(graph, instructions)

print(f'Success: {result.success}')  # Should be True
print(f'Original commits: {graph.commit_count()}')  # 5
print(f'New commits: {result.new_graph.commit_count()}')  # Should be 5 (not 4!)
print(f'All commits preserved: {result.new_graph.commit_count() == graph.commit_count()}')  # Should be True

# Verify merge commit has 2 parents
merge_commit = [c for c in result.new_graph.get_all_commits() if 'Merge' in c.message][0]
print(f'Merge commit has {len(merge_commit.parents)} parents')  # Should be 2
```

## API Reference

### `Commit`

```python
Commit(id: str, message: str, parents: List[str], content: Dict[str, str])
```

### `CommitGraph`

- `add_commit(commit)` - Add a commit to the graph
- `get_commit(id)` - Retrieve a commit by ID
- `get_parents(id)` - Get parent commit IDs
- `linearize_from_head()` - Get linear history from HEAD

### `Repository`

- `create_commit(id, message, parents, content)` - Create a new commit
- `get_history()` - Get commit history from HEAD
- `switch_branch(name, create)` - Switch or create branches
- `merge_branch(source)` - Merge a branch into current

### `interactive_rewrite(graph, instructions)`

Convenience function that creates a rewriter, plans, and executes in one call.

Returns `RewriteResult` with:
- `success: bool`
- `new_graph: CommitGraph`
- `message: str`
- `commits_processed: int`

## Running Tests

```bash
# Run all tests
python -m unittest discover tests/

# Run with verbose output
python -m unittest discover tests/ -v

# Run specific test file
python tests/test_rewrite.py
```

## License

MIT License - Free for educational and demonstration purposes.
