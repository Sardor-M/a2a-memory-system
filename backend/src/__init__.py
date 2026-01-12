"""
A2A Memory Layer - Package Exports
Based on Google's Context Engineering: Sessions & Memory whitepaper
"""

from .models import (
    Memory, MemoryType, MemorySubtype, MemoryScope, CreationMechanism,
    Event, Session, SessionState, AgentProfile, RollingSummary
)

from .vector_store import SimpleEmbedder, SemanticMemoryStore

from .memory_manager import MemoryManager, MemoryExtractor, MemoryConsolidator

from .session_manager import (
    SessionManager, CompactionStrategy,
    SlidingWindowCompaction, TokenBasedCompaction, SummarizationCompaction
)

from .a2a_integration import (
    A2AMessage, A2ATask, A2AMemoryBridge, SharedMemoryService
)

__version__ = "1.0.0"
__author__ = "A2A Memory Layer Team"

__all__ = [
    # Core Models
    'Memory', 'MemoryType', 'MemorySubtype', 'MemoryScope', 'CreationMechanism',
    'Event', 'Session', 'SessionState', 'AgentProfile', 'RollingSummary',

    # Vector Store
    'SimpleEmbedder', 'SemanticMemoryStore',

    # Memory Management
    'MemoryManager', 'MemoryExtractor', 'MemoryConsolidator',

    # Session Management
    'SessionManager', 'CompactionStrategy',
    'SlidingWindowCompaction', 'TokenBasedCompaction', 'SummarizationCompaction',

    # A2A Integration
    'A2AMessage', 'A2ATask', 'A2AMemoryBridge', 'SharedMemoryService',
]