"""
Repository utilities for the mini version control system.
"""

from typing import List, Optional, Dict
from .commit import Commit, CommitGraph


class Repository:
    """
    A simple repository that manages a commit graph and provides
    convenience methods for common operations.
    """
    
    def __init__(self, name: str = "default"):
        self.name = name
        self.graph = CommitGraph()
        self._branch_heads: Dict[str, str] = {}
        self._current_branch: str = "main"
    
    def create_commit(
        self,
        commit_id: str,
        message: str,
        parents: Optional[List[str]] = None,
        content: Optional[Dict[str, str]] = None
    ) -> Commit:
        """
        Creates a new commit and adds it to the repository.
        
        Args:
            commit_id: Unique identifier for the commit
            message: Commit message
            parents: List of parent commit ids
            content: File contents as a dictionary
        
        Returns:
            The created Commit object
        """
        if parents is None:
            parents = []
            if self.graph.head:
                parents = [self.graph.head]
        
        if content is None:
            content = {}
        
        commit = Commit(
            id=commit_id,
            message=message,
            parents=parents,
            content=content
        )
        
        self.graph.add_commit(commit)
        self.graph.head = commit_id
        self._branch_heads[self._current_branch] = commit_id
        
        return commit
    
    def get_commit(self, commit_id: str) -> Optional[Commit]:
        """Retrieves a commit by id."""
        return self.graph.get_commit(commit_id)
    
    def get_history(self) -> List[Commit]:
        """Returns the linear history from HEAD."""
        commit_ids = self.graph.linearize_from_head()
        return [self.graph.get_commit(cid) for cid in commit_ids]
    
    def switch_branch(self, branch_name: str, create: bool = False) -> bool:
        """Switches to a branch, optionally creating it."""
        if branch_name in self._branch_heads:
            self._current_branch = branch_name
            self.graph.head = self._branch_heads[branch_name]
            return True
        elif create:
            self._current_branch = branch_name
            self._branch_heads[branch_name] = self.graph.head
            return True
        return False
    
    def merge_branch(self, source_branch: str) -> Optional[Commit]:
        """
        Creates a merge commit combining current branch with source branch.
        
        Returns:
            The merge commit, or None if the merge cannot be performed
        """
        if source_branch not in self._branch_heads:
            return None
        
        source_head = self._branch_heads[source_branch]
        current_head = self.graph.head
        
        if source_head == current_head:
            return None
        
        merge_id = f"merge-{current_head[:4]}-{source_head[:4]}"
        
        # Combine contents from both branches
        current_commit = self.graph.get_commit(current_head)
        source_commit = self.graph.get_commit(source_head)
        
        merged_content = {}
        if current_commit:
            merged_content.update(current_commit.content)
        if source_commit:
            merged_content.update(source_commit.content)
        
        merge_commit = Commit(
            id=merge_id,
            message=f"Merge {source_branch} into {self._current_branch}",
            parents=[current_head, source_head],
            content=merged_content
        )
        
        self.graph.add_commit(merge_commit)
        self.graph.head = merge_id
        self._branch_heads[self._current_branch] = merge_id
        
        return merge_commit
    
    def get_branch_head(self, branch_name: str) -> Optional[str]:
        """Returns the HEAD commit id of a branch."""
        return self._branch_heads.get(branch_name)
    
    def list_branches(self) -> List[str]:
        """Returns all branch names."""
        return list(self._branch_heads.keys())


def build_linear_history(messages: List[str]) -> Repository:
    """
    Helper function to build a repository with a simple linear history.
    
    Args:
        messages: List of commit messages
    
    Returns:
        A Repository with commits created from the messages
    """
    repo = Repository()
    
    for i, message in enumerate(messages):
        commit_id = f"c{i+1}"
        repo.create_commit(commit_id, message, content={"file.txt": f"content-{i+1}"})
    
    return repo


def format_history(commits: List[Commit]) -> str:
    """Formats a list of commits for display."""
    lines = []
    for commit in commits:
        parent_str = ", ".join(commit.parents) if commit.parents else "(root)"
        lines.append(f"[{commit.id}] {commit.message} (parents: {parent_str})")
    return "\n".join(lines)
