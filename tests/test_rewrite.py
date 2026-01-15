"""
Tests for the interactive rewrite functionality.

These tests cover the basic rewrite operations on linear histories.
"""

import unittest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.commit import Commit, CommitGraph
from src.repository import Repository, build_linear_history
from src.rewriter import (
    RewriteAction,
    RewriteState,
    RewriteInstruction,
    RewriteResult,
    HistoryRewriter,
    interactive_rewrite
)


class TestCommitGraph(unittest.TestCase):
    """Tests for the CommitGraph class."""
    
    def test_add_and_get_commit(self):
        """Test adding and retrieving commits."""
        graph = CommitGraph()
        commit = Commit(id="c1", message="Initial commit", parents=[])
        graph.add_commit(commit)
        
        retrieved = graph.get_commit("c1")
        self.assertEqual(retrieved.id, "c1")
        self.assertEqual(retrieved.message, "Initial commit")
    
    def test_linear_history(self):
        """Test building a linear commit history."""
        graph = CommitGraph()
        
        c1 = Commit(id="c1", message="First", parents=[])
        c2 = Commit(id="c2", message="Second", parents=["c1"])
        c3 = Commit(id="c3", message="Third", parents=["c2"])
        
        graph.add_commit(c1)
        graph.add_commit(c2)
        graph.add_commit(c3)
        graph.head = "c3"
        
        linear = graph.linearize_from_head()
        self.assertEqual(linear, ["c3", "c2", "c1"])

    def test_topological_order_from_head_with_merge(self):
        """Topological order should include all reachable commits and respect parent-before-child ordering."""
        graph = CommitGraph()
        # Build a merge DAG: c1 -> c2 -> c3, c2 -> c4, merge c5 parents c3,c4
        c1 = Commit(id='c1', message='Initial', parents=[])
        c2 = Commit(id='c2', message='Base', parents=['c1'])
        c3 = Commit(id='c3', message='Main', parents=['c2'])
        c4 = Commit(id='c4', message='Feature', parents=['c2'])
        c5 = Commit(id='c5', message='Merge', parents=['c3', 'c4'])
        for c in (c1, c2, c3, c4, c5):
            graph.add_commit(c)
        graph.head = 'c5'

        order = graph.topological_order_from_head()
        self.assertEqual(len(order), 5)
        # Parents must precede children
        self.assertLess(order.index('c1'), order.index('c2'))
        self.assertLess(order.index('c2'), order.index('c3'))
        self.assertLess(order.index('c2'), order.index('c4'))
        self.assertLess(order.index('c3'), order.index('c5'))
        self.assertLess(order.index('c4'), order.index('c5'))
        # All reachable commits are present
        self.assertSetEqual(set(order), {'c1', 'c2', 'c3', 'c4', 'c5'})
    
    def test_get_parents(self):
        """Test retrieving parent commits."""
        graph = CommitGraph()
        
        c1 = Commit(id="c1", message="First", parents=[])
        c2 = Commit(id="c2", message="Second", parents=["c1"])
        
        graph.add_commit(c1)
        graph.add_commit(c2)
        
        self.assertEqual(graph.get_parents("c1"), [])
        self.assertEqual(graph.get_parents("c2"), ["c1"])


class TestRepository(unittest.TestCase):
    """Tests for the Repository class."""
    
    def test_create_linear_commits(self):
        """Test creating a sequence of commits."""
        repo = Repository("test-repo")
        
        repo.create_commit("c1", "Initial commit", parents=[])
        repo.create_commit("c2", "Add feature")
        repo.create_commit("c3", "Fix bug")
        
        history = repo.get_history()
        self.assertEqual(len(history), 3)
        self.assertEqual(history[0].id, "c3")
        self.assertEqual(history[2].id, "c1")
    
    def test_build_linear_history_helper(self):
        """Test the build_linear_history helper function."""
        repo = build_linear_history([
            "Initial commit",
            "Add feature A",
            "Add feature B"
        ])
        
        history = repo.get_history()
        self.assertEqual(len(history), 3)


class TestHistoryRewriter(unittest.TestCase):
    """Tests for the HistoryRewriter class."""
    
    def setUp(self):
        """Set up a simple linear repository for testing."""
        self.graph = CommitGraph()
        
        c1 = Commit(id="c1", message="Initial", parents=[], content={"file.txt": "v1"})
        c2 = Commit(id="c2", message="Update", parents=["c1"], content={"file.txt": "v2"})
        c3 = Commit(id="c3", message="Final", parents=["c2"], content={"file.txt": "v3"})
        
        self.graph.add_commit(c1)
        self.graph.add_commit(c2)
        self.graph.add_commit(c3)
        self.graph.head = "c3"
    
    def test_rewriter_initial_state(self):
        """Test that the rewriter starts in INITIALIZED state."""
        rewriter = HistoryRewriter(self.graph)
        self.assertEqual(rewriter.state, RewriteState.INITIALIZED)
    
    def test_pick_all_commits(self):
        """Test picking all commits without changes."""
        instructions = [
            RewriteInstruction(RewriteAction.PICK, "c1"),
            RewriteInstruction(RewriteAction.PICK, "c2"),
            RewriteInstruction(RewriteAction.PICK, "c3"),
        ]
        
        result = interactive_rewrite(self.graph, instructions)
        
        self.assertTrue(result.success)
        self.assertEqual(result.commits_processed, 3)
        self.assertIsNotNone(result.new_graph)
        self.assertEqual(result.new_graph.commit_count(), 3)
    
    def test_drop_middle_commit(self):
        """Test dropping a commit from the middle of history."""
        instructions = [
            RewriteInstruction(RewriteAction.PICK, "c1"),
            RewriteInstruction(RewriteAction.DROP, "c2"),
            RewriteInstruction(RewriteAction.PICK, "c3"),
        ]
        
        result = interactive_rewrite(self.graph, instructions)
        
        self.assertTrue(result.success)
        self.assertIsNotNone(result.new_graph)
        self.assertEqual(result.new_graph.commit_count(), 2)
    
    def test_squash_commits(self):
        """Test squashing two commits together."""
        instructions = [
            RewriteInstruction(RewriteAction.PICK, "c1"),
            RewriteInstruction(RewriteAction.PICK, "c2"),
            RewriteInstruction(RewriteAction.SQUASH, "c3"),
        ]
        
        result = interactive_rewrite(self.graph, instructions)
        
        self.assertTrue(result.success)
        self.assertIsNotNone(result.new_graph)
        # c2 and c3 should be combined
        self.assertEqual(result.new_graph.commit_count(), 2)
    
    def test_reword_commit(self):
        """Test changing a commit message."""
        instructions = [
            RewriteInstruction(RewriteAction.PICK, "c1"),
            RewriteInstruction(RewriteAction.REWORD, "c2", new_message="Updated message"),
            RewriteInstruction(RewriteAction.PICK, "c3"),
        ]
        
        result = interactive_rewrite(self.graph, instructions)
        
        self.assertTrue(result.success)
        self.assertIsNotNone(result.new_graph)
        
        # Find the reworded commit
        all_commits = result.new_graph.get_all_commits()
        reworded = [c for c in all_commits if "Updated message" in c.message]
        self.assertEqual(len(reworded), 1)
    
    def test_invalid_commit_reference(self):
        """Test that referencing a non-existent commit fails."""
        instructions = [
            RewriteInstruction(RewriteAction.PICK, "nonexistent"),
        ]
        
        result = interactive_rewrite(self.graph, instructions)
        
        self.assertFalse(result.success)
    
    def test_empty_instructions(self):
        """Test rewriting with no instructions (implicit pick all)."""
        result = interactive_rewrite(self.graph, [])
        
        self.assertTrue(result.success)
        self.assertIsNotNone(result.new_graph)
    
    def test_drop_all_except_first(self):
        """Test dropping all commits except the first."""
        instructions = [
            RewriteInstruction(RewriteAction.PICK, "c1"),
            RewriteInstruction(RewriteAction.DROP, "c2"),
            RewriteInstruction(RewriteAction.DROP, "c3"),
        ]
        
        result = interactive_rewrite(self.graph, instructions)
        
        self.assertTrue(result.success)
        self.assertIsNotNone(result.new_graph)
        self.assertEqual(result.new_graph.commit_count(), 1)
    
    def test_rewrite_preserves_content(self):
        """Test that rewriting preserves commit content."""
        instructions = [
            RewriteInstruction(RewriteAction.PICK, "c1"),
            RewriteInstruction(RewriteAction.PICK, "c2"),
            RewriteInstruction(RewriteAction.PICK, "c3"),
        ]
        
        result = interactive_rewrite(self.graph, instructions)
        
        self.assertTrue(result.success)
        
        # Check that content is preserved
        head_commit = result.new_graph.get_commit(result.new_graph.head)
        self.assertIn("file.txt", head_commit.content)


class TestHistoryRewriterWithMerges(unittest.TestCase):
    """Tests for rewriting non-linear histories with merges."""

    def _build_merge_graph(self) -> CommitGraph:
        graph = CommitGraph()
        c1 = Commit(id='c1', message='Initial commit', parents=[], content={'file.txt': 'v1'})
        c2 = Commit(id='c2', message='Add base feature', parents=['c1'], content={'file.txt': 'v2'})
        c3 = Commit(id='c3', message='Main branch work', parents=['c2'], content={'main.txt': 'main'})
        c4 = Commit(id='c4', message='Feature branch work', parents=['c2'], content={'feature.txt': 'feature'})
        c5 = Commit(id='c5', message='Merge feature into main', parents=['c3', 'c4'], content={'merged.txt': 'merged'})
        for c in (c1, c2, c3, c4, c5):
            graph.add_commit(c)
        graph.head = 'c5'
        return graph

    def test_pick_all_commits_preserves_merge_topology(self):
        """Picking all commits in a merge DAG should not drop any commit and should preserve merge parents."""
        graph = self._build_merge_graph()
        instructions = [
            RewriteInstruction(RewriteAction.PICK, 'c1'),
            RewriteInstruction(RewriteAction.PICK, 'c2'),
            RewriteInstruction(RewriteAction.PICK, 'c3'),
            RewriteInstruction(RewriteAction.PICK, 'c4'),
            RewriteInstruction(RewriteAction.PICK, 'c5'),
        ]

        result = interactive_rewrite(graph, instructions)

        self.assertTrue(result.success)
        self.assertIsNotNone(result.new_graph)
        self.assertEqual(result.commits_processed, 5)
        self.assertEqual(result.new_graph.commit_count(), 5)

        # Ensure the feature branch commit was not dropped
        self.assertIsNotNone(result.new_graph.get_commit('new-c4'))

        # Verify merge commit has both parents mapped
        merge_commit = result.new_graph.get_commit('new-c5')
        self.assertIsNotNone(merge_commit)
        self.assertEqual(len(merge_commit.parents), 2)
        self.assertSetEqual(set(merge_commit.parents), {'new-c3', 'new-c4'})

    def test_empty_instructions_defaults_to_pick_all_in_dag(self):
        """With no instructions, all reachable commits in a merge DAG should be processed and retained by default."""
        graph = self._build_merge_graph()
        result = interactive_rewrite(graph, [])

        self.assertTrue(result.success)
        self.assertIsNotNone(result.new_graph)
        self.assertEqual(result.commits_processed, 5)
        self.assertEqual(result.new_graph.commit_count(), 5)

        merge_commit = result.new_graph.get_commit('new-c5')
        self.assertIsNotNone(merge_commit)
        self.assertEqual(len(merge_commit.parents), 2)
        self.assertSetEqual(set(merge_commit.parents), {'new-c3', 'new-c4'})


class TestRewriterStateMachine(unittest.TestCase):
    """Tests for the rewriter state machine transitions."""
    
    def setUp(self):
        """Set up a test graph."""
        self.graph = CommitGraph()
        c1 = Commit(id="c1", message="First", parents=[])
        c2 = Commit(id="c2", message="Second", parents=["c1"])
        self.graph.add_commit(c1)
        self.graph.add_commit(c2)
        self.graph.head = "c2"
    
    def test_state_transitions_success(self):
        """Test state transitions during successful rewrite."""
        rewriter = HistoryRewriter(self.graph)
        
        self.assertEqual(rewriter.state, RewriteState.INITIALIZED)
        
        rewriter.plan([RewriteInstruction(RewriteAction.PICK, "c1")])
        self.assertEqual(rewriter.state, RewriteState.EXECUTING)
        
        result = rewriter.execute()
        self.assertEqual(rewriter.state, RewriteState.COMPLETED)
        self.assertTrue(result.success)
    
    def test_abort_operation(self):
        """Test aborting a rewrite operation."""
        rewriter = HistoryRewriter(self.graph)
        rewriter.plan([RewriteInstruction(RewriteAction.PICK, "c1")])
        
        rewriter.abort()
        
        self.assertEqual(rewriter.state, RewriteState.ABORTED)
    
    def test_cannot_execute_without_plan(self):
        """Test that execution fails without a plan."""
        rewriter = HistoryRewriter(self.graph)
        
        result = rewriter.execute()
        
        self.assertFalse(result.success)
        self.assertEqual(result.message, "Invalid state for execution")


if __name__ == "__main__":
    unittest.main()
