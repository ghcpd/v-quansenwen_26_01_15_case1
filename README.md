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

The interactive rewriter uses a **topological traversal** to process all commits reachable from HEAD:

1. **Collect all reachable commits**: Starting from HEAD, the rewriter traverses all parent pointers (not just the first parent) to find every commit in the graph.

2. **Topological sort**: Commits are sorted so that parents are always processed before children. This is done using Kahn's algorithm.

3. **Process each commit**: Each commit is processed according to its instruction (PICK, DROP, SQUASH, REWORD).

4. **Map all parents**: When creating a new commit, ALL of its original parents are mapped to their rewritten counterparts. This preserves merge topology—if a commit had 2 parents (a merge commit), the rewritten commit will also have 2 parents.

This approach correctly handles:
- Linear histories (simple parent chains)
- Branching histories (multiple children from one commit)
- Merge commits (multiple parents pointing to one commit)
- Octopus merges (more than 2 parents)

## How to Verify

### Run All Tests

```bash
python -m unittest discover tests/ -v
```

### Verify Non-Linear DAG Rewriting

Run the following snippet to confirm that merge DAGs are correctly rewritten:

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
print(f'New commits: {result.new_graph.commit_count()}')  # 5 (all preserved!)

# Verify merge commit has both parents
merge = result.new_graph.get_commit('new-c5')
print(f'Merge parents: {merge.parents}')  # ['new-c3', 'new-c4']
```

Expected output:
```
Success: True
Original commits: 5
New commits: 5
Merge parents: ['new-c3', 'new-c4']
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
