"""
Interactive rewrite logic for the mini version control system.

This module implements the core rewrite functionality that allows
users to modify commit history through a sequence of actions.
"""

from enum import Enum, auto
from dataclasses import dataclass
from typing import List, Optional, Dict
from .commit import Commit, CommitGraph


class RewriteAction(Enum):
    """Actions that can be applied during an interactive rewrite."""
    PICK = auto()      # Keep the commit as-is
    SQUASH = auto()    # Combine with previous commit
    DROP = auto()      # Remove the commit
    REWORD = auto()    # Change the commit message


class RewriteState(Enum):
    """States of the rewrite operation state machine."""
    INITIALIZED = auto()
    PLANNING = auto()
    EXECUTING = auto()
    COMMITTING = auto()
    COMPLETED = auto()
    ABORTED = auto()


@dataclass
class RewriteInstruction:
    """A single instruction in a rewrite plan."""
    action: RewriteAction
    commit_id: str
    new_message: Optional[str] = None


@dataclass
class RewriteResult:
    """Result of a rewrite operation."""
    success: bool
    new_graph: Optional[CommitGraph]
    message: str
    commits_processed: int


class HistoryRewriter:
    """
    Implements interactive history rewriting with a state machine approach.
    
    The rewriter walks through the commit history and applies a sequence
    of user-specified instructions to create a new, modified history.
    """
    
    def __init__(self, graph: CommitGraph):
        self._original_graph = graph
        self._new_graph: Optional[CommitGraph] = None
        self._state = RewriteState.INITIALIZED
        self._instructions: List[RewriteInstruction] = []
        self._commit_mapping: Dict[str, str] = {}
        self._processed_commits: List[str] = []
        self._pending_squash: Optional[Commit] = None
    
    @property
    def state(self) -> RewriteState:
        """Returns the current state of the rewriter."""
        return self._state
    
    def plan(self, instructions: List[RewriteInstruction]) -> bool:
        """
        Sets up the rewrite plan with the given instructions.
        
        Args:
            instructions: List of rewrite instructions to apply
        
        Returns:
            True if planning was successful, False otherwise
        """
        if self._state != RewriteState.INITIALIZED:
            return False
        
        self._instructions = instructions.copy()
        self._state = RewriteState.PLANNING
        
        # Validate all commits exist
        for instr in self._instructions:
            if not self._original_graph.get_commit(instr.commit_id):
                self._state = RewriteState.ABORTED
                return False
        
        self._state = RewriteState.EXECUTING
        return True
    
    def execute(self) -> RewriteResult:
        """
        Executes the rewrite plan and produces a new commit graph.
        
        Returns:
            RewriteResult containing the outcome of the operation
        """
        if self._state != RewriteState.EXECUTING:
            return RewriteResult(
                success=False,
                new_graph=None,
                message="Invalid state for execution",
                commits_processed=0
            )
        
        self._new_graph = CommitGraph()
        
        # Build instruction lookup for quick access
        instruction_map = {instr.commit_id: instr for instr in self._instructions}
        
        # Get topological traversal order (all commits reachable from HEAD)
        topo_order = self._get_topological_commit_order()
        
        for commit_id in topo_order:
            original_commit = self._original_graph.get_commit(commit_id)
            if not original_commit:
                continue
            
            instruction = instruction_map.get(commit_id)
            
            if instruction is None:
                # No instruction for this commit - pick by default
                instruction = RewriteInstruction(RewriteAction.PICK, commit_id)
            
            self._state = RewriteState.COMMITTING
            
            if instruction.action == RewriteAction.DROP:
                # Skip this commit entirely
                self._processed_commits.append(commit_id)
                continue
            
            elif instruction.action == RewriteAction.SQUASH:
                # Combine with the pending commit
                if self._pending_squash is not None:
                    combined_content = {**self._pending_squash.content, **original_commit.content}
                    combined_message = f"{self._pending_squash.message}\n\n{original_commit.message}"
                    self._pending_squash = Commit(
                        id=self._pending_squash.id,
                        message=combined_message,
                        parents=self._pending_squash.parents,
                        content=combined_content
                    )
                self._processed_commits.append(commit_id)
                continue
            
            elif instruction.action == RewriteAction.REWORD:
                # Finalize any pending squash first
                if self._pending_squash is not None:
                    self._new_graph.add_commit(self._pending_squash)
                    self._pending_squash = None
                
                # Create reworded commit with all parents mapped
                new_parents = self._map_all_parents(original_commit)
                new_commit = Commit(
                    id=f"new-{original_commit.id}",
                    message=instruction.new_message or original_commit.message,
                    parents=new_parents,
                    content=original_commit.content.copy()
                )
                self._new_graph.add_commit(new_commit)
                self._commit_mapping[original_commit.id] = new_commit.id
                self._processed_commits.append(commit_id)
            
            elif instruction.action == RewriteAction.PICK:
                # Finalize any pending squash first
                if self._pending_squash is not None:
                    self._new_graph.add_commit(self._pending_squash)
                    self._pending_squash = None
                
                # Create the new commit with updated parents (all parents mapped)
                new_parents = self._map_all_parents(original_commit)
                new_commit = Commit(
                    id=f"new-{original_commit.id}",
                    message=original_commit.message,
                    parents=new_parents,
                    content=original_commit.content.copy()
                )
                
                # Check if next commit will be squashed
                next_instruction = self._peek_next_instruction(commit_id, instruction_map, topo_order)
                if next_instruction and next_instruction.action == RewriteAction.SQUASH:
                    self._pending_squash = new_commit
                else:
                    self._new_graph.add_commit(new_commit)
                
                self._commit_mapping[original_commit.id] = new_commit.id
                self._processed_commits.append(commit_id)
        
        # Finalize any remaining pending squash
        if self._pending_squash is not None:
            self._new_graph.add_commit(self._pending_squash)
        
        # Set the new HEAD to the rewritten version of the original HEAD
        original_head = self._original_graph.head
        if original_head and original_head in self._commit_mapping:
            self._new_graph.head = self._commit_mapping[original_head]
        
        self._state = RewriteState.COMPLETED
        
        return RewriteResult(
            success=True,
            new_graph=self._new_graph,
            message="Rewrite completed successfully",
            commits_processed=len(self._processed_commits)
        )
    
    def _get_topological_commit_order(self) -> List[str]:
        """
        Returns ALL commits reachable from HEAD in topological order (parents before children).
        This ensures all branches and merge commits are processed correctly.
        """
        head = self._original_graph.head
        if not head:
            return []
        
        # First, collect all commits reachable from HEAD using BFS/DFS
        reachable = set()
        stack = [head]
        while stack:
            current = stack.pop()
            if current in reachable:
                continue
            reachable.add(current)
            commit = self._original_graph.get_commit(current)
            if commit:
                for parent_id in commit.parents:
                    if parent_id not in reachable:
                        stack.append(parent_id)
        
        # Kahn's algorithm for topological sort (parents before children)
        # Build in-degree map (only counting edges within reachable set)
        in_degree = {cid: 0 for cid in reachable}
        for cid in reachable:
            commit = self._original_graph.get_commit(cid)
            if commit:
                for parent_id in commit.parents:
                    if parent_id in reachable:
                        in_degree[cid] += 1
        
        # Start with root commits (in_degree == 0)
        queue = [cid for cid, deg in in_degree.items() if deg == 0]
        result = []
        
        while queue:
            # Sort for deterministic ordering
            queue.sort()
            current = queue.pop(0)
            result.append(current)
            
            # Reduce in_degree for children
            for child_id in reachable:
                child_commit = self._original_graph.get_commit(child_id)
                if child_commit and current in child_commit.parents:
                    in_degree[child_id] -= 1
                    if in_degree[child_id] == 0:
                        queue.append(child_id)
        
        return result
    
    def _map_all_parents(self, original_commit: Commit) -> List[str]:
        """
        Maps ALL original parent references to their new commit references.
        This preserves the full DAG structure including merge commits.
        Parents that were dropped are skipped.
        """
        new_parents = []
        for parent_id in original_commit.parents:
            if parent_id in self._commit_mapping:
                new_parents.append(self._commit_mapping[parent_id])
        return new_parents
    
    def _peek_next_instruction(
        self,
        current_id: str,
        instruction_map: Dict[str, RewriteInstruction],
        order: List[str]
    ) -> Optional[RewriteInstruction]:
        """Looks ahead to find the instruction for the next commit."""
        try:
            current_idx = order.index(current_id)
            if current_idx + 1 < len(order):
                next_id = order[current_idx + 1]
                return instruction_map.get(next_id)
        except ValueError:
            pass
        return None
    
    def abort(self) -> None:
        """Aborts the rewrite operation."""
        self._state = RewriteState.ABORTED
        self._new_graph = None
        self._pending_squash = None
    
    def get_processed_commits(self) -> List[str]:
        """Returns the list of commit ids that were processed."""
        return self._processed_commits.copy()


def interactive_rewrite(
    graph: CommitGraph,
    instructions: List[RewriteInstruction]
) -> RewriteResult:
    """
    Convenience function to perform an interactive rewrite.
    
    Args:
        graph: The original commit graph
        instructions: List of rewrite instructions
    
    Returns:
        RewriteResult with the outcome
    """
    rewriter = HistoryRewriter(graph)
    
    if not rewriter.plan(instructions):
        return RewriteResult(
            success=False,
            new_graph=None,
            message="Failed to create rewrite plan",
            commits_processed=0
        )
    
    return rewriter.execute()
