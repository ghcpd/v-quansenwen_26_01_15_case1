"""
Commit and DAG representation for the mini version control system.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Set


@dataclass
class Commit:
    """Represents a single commit in the version control system."""
    
    id: str
    message: str
    parents: List[str] = field(default_factory=list)
    content: Dict[str, str] = field(default_factory=dict)
    
    def __hash__(self):
        return hash(self.id)
    
    def __eq__(self, other):
        if not isinstance(other, Commit):
            return False
        return self.id == other.id


class CommitGraph:
    """
    Represents a directed acyclic graph (DAG) of commits.
    Supports both linear and branching histories.
    """
    
    def __init__(self):
        self._commits: Dict[str, Commit] = {}
        self._children: Dict[str, List[str]] = {}
        self._head: Optional[str] = None
    
    @property
    def head(self) -> Optional[str]:
        """Returns the current HEAD commit id."""
        return self._head
    
    @head.setter
    def head(self, commit_id: str):
        """Sets the HEAD to the specified commit."""
        if commit_id is not None and commit_id not in self._commits:
            raise ValueError(f"Commit {commit_id} not found in graph")
        self._head = commit_id
    
    def add_commit(self, commit: Commit) -> None:
        """Adds a commit to the graph."""
        self._commits[commit.id] = commit
        
        # Track children for each parent
        for parent_id in commit.parents:
            if parent_id not in self._children:
                self._children[parent_id] = []
            self._children[parent_id].append(commit.id)
        
        # Initialize children list for this commit
        if commit.id not in self._children:
            self._children[commit.id] = []
    
    def get_commit(self, commit_id: str) -> Optional[Commit]:
        """Retrieves a commit by its id."""
        return self._commits.get(commit_id)
    
    def get_parents(self, commit_id: str) -> List[str]:
        """Returns the parent ids of a commit."""
        commit = self._commits.get(commit_id)
        if commit:
            return commit.parents.copy()
        return []
    
    def get_children(self, commit_id: str) -> List[str]:
        """Returns the children ids of a commit."""
        return self._children.get(commit_id, []).copy()
    
    def get_all_commits(self) -> List[Commit]:
        """Returns all commits in the graph."""
        return list(self._commits.values())

    def get_reachable_from_head(self) -> Set[str]:
        """
        Returns the set of commit ids reachable from HEAD by traversing parents.
        Includes HEAD itself. If HEAD is None, returns an empty set.
        """
        if not self._head:
            return set()

        reachable: Set[str] = set()
        stack = [self._head]

        while stack:
            current = stack.pop()
            if current in reachable:
                continue
            reachable.add(current)
            commit = self._commits.get(current)
            if commit:
                for parent_id in commit.parents:
                    if parent_id not in reachable:
                        stack.append(parent_id)
        return reachable

    def topological_order_from_head(self) -> List[str]:
        """
        Returns a deterministic topological order of commits reachable from HEAD.
        Parents always appear before their children. Order is stable/sorted among
        eligible nodes to keep results reproducible.
        """
        reachable = self.get_reachable_from_head()
        if not reachable:
            return []

        # Compute indegree within the reachable subgraph
        indegree: Dict[str, int] = {cid: 0 for cid in reachable}
        for cid in reachable:
            commit = self._commits.get(cid)
            if not commit:
                continue
            for parent_id in commit.parents:
                if parent_id in reachable:
                    indegree[cid] += 1

        # Use a sorted list as a priority queue for deterministic order
        ready = sorted([cid for cid, deg in indegree.items() if deg == 0])
        order: List[str] = []

        while ready:
            current = ready.pop(0)
            order.append(current)
            for child_id in sorted(self.get_children(current)):
                if child_id not in indegree:
                    continue
                indegree[child_id] -= 1
                if indegree[child_id] == 0:
                    ready.append(child_id)
                    ready.sort()

        # If we couldn't consume all reachable nodes, the graph might be malformed.
        if len(order) != len(reachable):
            # Fallback: return reachable in arbitrary but stable sorted order to avoid silent drops.
            return sorted(reachable)

        return order
    
    def get_ancestors(self, commit_id: str) -> List[str]:
        """
        Returns all ancestors of a commit in topological order.
        Traverses the entire parent chain.
        """
        ancestors = []
        visited = set()
        stack = [commit_id]
        
        while stack:
            current = stack.pop()
            if current in visited:
                continue
            visited.add(current)
            
            commit = self._commits.get(current)
            if commit:
                for parent_id in commit.parents:
                    if parent_id not in visited:
                        ancestors.append(parent_id)
                        stack.append(parent_id)
        
        return ancestors
    
    def find_root(self) -> Optional[str]:
        """Finds the root commit (commit with no parents)."""
        for commit_id, commit in self._commits.items():
            if not commit.parents:
                return commit_id
        return None
    
    def linearize_from_head(self) -> List[str]:
        """
        Returns commits in linear order starting from HEAD.
        Follows the first parent chain only.
        """
        result = []
        current = self._head
        
        while current:
            result.append(current)
            commit = self._commits.get(current)
            if commit and commit.parents:
                current = commit.parents[0]
            else:
                current = None
        
        return result
    
    def commit_count(self) -> int:
        """Returns the total number of commits in the graph."""
        return len(self._commits)
