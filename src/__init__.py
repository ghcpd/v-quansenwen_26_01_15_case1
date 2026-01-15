"""
Mini VCS - A simplified version control system for demonstration purposes.
"""

from .commit import Commit, CommitGraph
from .repository import Repository, build_linear_history, format_history
from .rewriter import (
    RewriteAction,
    RewriteState,
    RewriteInstruction,
    RewriteResult,
    HistoryRewriter,
    interactive_rewrite
)

__all__ = [
    "Commit",
    "CommitGraph",
    "Repository",
    "build_linear_history",
    "format_history",
    "RewriteAction",
    "RewriteState",
    "RewriteInstruction",
    "RewriteResult",
    "HistoryRewriter",
    "interactive_rewrite",
]

__version__ = "0.1.0"
