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


class TestNonLinearDAGRewrite(unittest.TestCase):
    """Tests for rewriting non-linear commit graphs (DAGs) with branches and merges."""
    
    def setUp(self):
        r"""
        Set up a branching + merge DAG for testing.
        
        Graph structure:
            c1 (root)
            |
            c2 (main branch)
           / \
          c3   c4 (feature branch)
           \   /
            c5 (merge commit with TWO parents: c3 and c4)
        """
        self.graph = CommitGraph()
        
        c1 = Commit(id='c1', message='Initial commit', parents=[], content={'file.txt': 'v1'})
        c2 = Commit(id='c2', message='Add base feature', parents=['c1'], content={'file.txt': 'v2'})
        c3 = Commit(id='c3', message='Main branch work', parents=['c2'], content={'main.txt': 'main'})
        c4 = Commit(id='c4', message='Feature branch work', parents=['c2'], content={'feature.txt': 'feature'})
        c5 = Commit(id='c5', message='Merge feature into main', parents=['c3', 'c4'], content={'merged.txt': 'merged'})
        
        self.graph.add_commit(c1)
        self.graph.add_commit(c2)
        self.graph.add_commit(c3)
        self.graph.add_commit(c4)
        self.graph.add_commit(c5)
        self.graph.head = 'c5'
    
    def test_pick_all_preserves_commit_count(self):
        """Test that picking all commits in a DAG preserves all commits."""
        instructions = [
            RewriteInstruction(RewriteAction.PICK, 'c1'),
            RewriteInstruction(RewriteAction.PICK, 'c2'),
            RewriteInstruction(RewriteAction.PICK, 'c3'),
            RewriteInstruction(RewriteAction.PICK, 'c4'),
            RewriteInstruction(RewriteAction.PICK, 'c5'),
        ]
        
        result = interactive_rewrite(self.graph, instructions)
        
        self.assertTrue(result.success)
        self.assertEqual(self.graph.commit_count(), 5)
        self.assertEqual(result.new_graph.commit_count(), 5)
        self.assertEqual(result.commits_processed, 5)
    
    def test_merge_commit_has_two_parents(self):
        """Test that a merge commit in the rewritten graph has expected number of parents."""
        instructions = [
            RewriteInstruction(RewriteAction.PICK, 'c1'),
            RewriteInstruction(RewriteAction.PICK, 'c2'),
            RewriteInstruction(RewriteAction.PICK, 'c3'),
            RewriteInstruction(RewriteAction.PICK, 'c4'),
            RewriteInstruction(RewriteAction.PICK, 'c5'),
        ]
        
        result = interactive_rewrite(self.graph, instructions)
        
        self.assertTrue(result.success)
        
        # Find the rewritten merge commit (new-c5)
        merge_commit = result.new_graph.get_commit('new-c5')
        self.assertIsNotNone(merge_commit)
        self.assertEqual(len(merge_commit.parents), 2)
        self.assertIn('new-c3', merge_commit.parents)
        self.assertIn('new-c4', merge_commit.parents)
    
    def test_drop_branch_commit(self):
        """Test dropping a commit from a branch."""
        instructions = [
            RewriteInstruction(RewriteAction.PICK, 'c1'),
            RewriteInstruction(RewriteAction.PICK, 'c2'),
            RewriteInstruction(RewriteAction.PICK, 'c3'),
            RewriteInstruction(RewriteAction.DROP, 'c4'),  # Drop feature branch commit
            RewriteInstruction(RewriteAction.PICK, 'c5'),
        ]
        
        result = interactive_rewrite(self.graph, instructions)
        
        self.assertTrue(result.success)
        self.assertEqual(result.new_graph.commit_count(), 4)
        
        # Merge commit should now only have one parent (c3's rewrite)
        merge_commit = result.new_graph.get_commit('new-c5')
        self.assertIsNotNone(merge_commit)
        self.assertEqual(len(merge_commit.parents), 1)
        self.assertIn('new-c3', merge_commit.parents)
    
    def test_reword_branch_commit(self):
        """Test rewording a commit on a branch."""
        instructions = [
            RewriteInstruction(RewriteAction.PICK, 'c1'),
            RewriteInstruction(RewriteAction.PICK, 'c2'),
            RewriteInstruction(RewriteAction.PICK, 'c3'),
            RewriteInstruction(RewriteAction.REWORD, 'c4', new_message='Renamed feature work'),
            RewriteInstruction(RewriteAction.PICK, 'c5'),
        ]
        
        result = interactive_rewrite(self.graph, instructions)
        
        self.assertTrue(result.success)
        self.assertEqual(result.new_graph.commit_count(), 5)
        
        # Find the reworded commit
        reworded = result.new_graph.get_commit('new-c4')
        self.assertIsNotNone(reworded)
        self.assertEqual(reworded.message, 'Renamed feature work')
    
    def test_all_branch_commits_reachable(self):
        """Test that all commits from both branches are in the result."""
        instructions = [
            RewriteInstruction(RewriteAction.PICK, 'c1'),
            RewriteInstruction(RewriteAction.PICK, 'c2'),
            RewriteInstruction(RewriteAction.PICK, 'c3'),
            RewriteInstruction(RewriteAction.PICK, 'c4'),
            RewriteInstruction(RewriteAction.PICK, 'c5'),
        ]
        
        result = interactive_rewrite(self.graph, instructions)
        
        self.assertTrue(result.success)
        
        # All expected commits should exist
        all_ids = [c.id for c in result.new_graph.get_all_commits()]
        self.assertIn('new-c1', all_ids)
        self.assertIn('new-c2', all_ids)
        self.assertIn('new-c3', all_ids)
        self.assertIn('new-c4', all_ids)
        self.assertIn('new-c5', all_ids)
    
    def test_octopus_merge(self):
        """Test a merge commit with more than 2 parents (octopus merge)."""
        graph = CommitGraph()
        
        c1 = Commit(id='c1', message='Initial', parents=[], content={})
        c2 = Commit(id='c2', message='Branch A', parents=['c1'], content={})
        c3 = Commit(id='c3', message='Branch B', parents=['c1'], content={})
        c4 = Commit(id='c4', message='Branch C', parents=['c1'], content={})
        c5 = Commit(id='c5', message='Octopus merge', parents=['c2', 'c3', 'c4'], content={})
        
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
        
        self.assertTrue(result.success)
        self.assertEqual(result.new_graph.commit_count(), 5)
        
        # Octopus merge should have 3 parents
        merge_commit = result.new_graph.get_commit('new-c5')
        self.assertIsNotNone(merge_commit)
        self.assertEqual(len(merge_commit.parents), 3)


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
