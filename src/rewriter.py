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
        
        # Reset per-execution state
        self._new_graph = CommitGraph()
        self._processed_commits = []
        self._commit_mapping = {}
        self._pending_squash = None
        
        # Build instruction lookup for quick access
        instruction_map = {instr.commit_id: instr for instr in self._instructions}
        
        # Get deterministic topological traversal order from the original graph (root -> HEAD)
        traversal_order = self._get_linear_commit_order()
        reachable_count = len(traversal_order)
        
        previous_new_commit: Optional[Commit] = None
        
        for commit_id in traversal_order:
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
                    previous_new_commit = self._pending_squash
                    self._pending_squash = None
                
                # Create reworded commit
                new_parents = self._map_parents(original_commit)
                new_commit = Commit(
                    id=f"new-{original_commit.id}",
                    message=instruction.new_message or original_commit.message,
                    parents=new_parents,
                    content=original_commit.content.copy()
                )
                self._new_graph.add_commit(new_commit)
                self._commit_mapping[original_commit.id] = new_commit.id
                previous_new_commit = new_commit
                self._processed_commits.append(commit_id)
            
            elif instruction.action == RewriteAction.PICK:
                # Finalize any pending squash first
                if self._pending_squash is not None:
                    self._new_graph.add_commit(self._pending_squash)
                    previous_new_commit = self._pending_squash
                    self._pending_squash = None
                
                # Create the new commit with updated parents
                new_parents = self._map_parents(original_commit)
                new_commit = Commit(
                    id=f"new-{original_commit.id}",
                    message=original_commit.message,
                    parents=new_parents,
                    content=original_commit.content.copy()
                )
                
                # Check if next commit will be squashed
                next_instruction = self._peek_next_instruction(commit_id, instruction_map, traversal_order)
                if next_instruction and next_instruction.action == RewriteAction.SQUASH:
                    self._pending_squash = new_commit
                else:
                    self._new_graph.add_commit(new_commit)
                    previous_new_commit = new_commit
                
                self._commit_mapping[original_commit.id] = new_commit.id
                self._processed_commits.append(commit_id)
        
        # Finalize any remaining pending squash
        if self._pending_squash is not None:
            self._new_graph.add_commit(self._pending_squash)
            previous_new_commit = self._pending_squash
        
        # Set the new HEAD to the rewritten counterpart of the original HEAD
        new_head_id = None
        if self._original_graph.head:
            new_head_id = self._commit_mapping.get(self._original_graph.head)
        if not new_head_id and previous_new_commit:
            new_head_id = previous_new_commit.id
        if new_head_id:
            self._new_graph.head = new_head_id

        # Ensure we've processed all reachable commits (including dropped ones)
        if len(self._processed_commits) != reachable_count:
            self._state = RewriteState.ABORTED
            return RewriteResult(
                success=False,
                new_graph=None,
                message=(
                    "Rewrite incomplete: processed "
                    f"{len(self._processed_commits)} of {reachable_count} reachable commits"
                ),
                commits_processed=len(self._processed_commits)
            )
        
        self._state = RewriteState.COMPLETED
        
        return RewriteResult(
            success=True,
            new_graph=self._new_graph,
            message="Rewrite completed successfully",
            commits_processed=len(self._processed_commits)
        )
    
    def _get_linear_commit_order(self) -> List[str]:
        """
        Returns commits in order for rewriting.
        Traverses the reachable DAG from root(s) to HEAD in topological order.
        Parents always appear before their children.
        """
        return self._original_graph.topological_order_from_head()
    
    def _map_parents(self, original_commit: Commit) -> List[str]:
        """Maps original parent references to new commit references, preserving merge parents."""
        mapped: List[str] = []
        for parent_id in original_commit.parents:
            new_parent_id = self._commit_mapping.get(parent_id)
            if new_parent_id:
                mapped.append(new_parent_id)
        return mapped
    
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
