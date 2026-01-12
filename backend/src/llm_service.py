"""
A2A Memory Layer - LLM Service
Integrates Ollama (Phi-4 mini) with the memory system for intelligent agents.
"""

import ollama
from typing import Dict, List, Any, Optional
from datetime import datetime

from models import Memory, MemoryType, MemorySubtype, Session
from memory_manager import MemoryManager
from session_manager import SessionManager
from a2a_integration import A2AMemoryBridge


class LLMService:
    """
    Service that connects Ollama LLM with the A2A memory system.
    Provides intelligent responses with memory and context awareness.
    """

    def __init__(self,
                 model_name: str = "phi4-mini",  # Use phi4-mini model
                 max_context_tokens: int = 128000):
        self.model_name = model_name
        self.max_context_tokens = max_context_tokens
        self.ollama_client = ollama

    def generate_response(self,
                         prompt: str,
                         context: Dict[str, Any],
                         agent_id: str,
                         temperature: float = 0.7) -> str:
        """
        Generate an intelligent response using Ollama with memory context.
        """

        # Build the full prompt with memory context
        full_prompt = self._build_contextual_prompt(prompt, context, agent_id)

        try:
            response = self.ollama_client.generate(
                model=self.model_name,
                prompt=full_prompt,
                options={
                    'temperature': temperature,
                    'num_ctx': min(self.max_context_tokens, 32768),  # Ollama context limit
                    'top_p': 0.9,
                }
            )

            return response['response'].strip()

        except Exception as e:
            print(f"LLM Error: {e}")
            return f"I apologize, but I'm having trouble processing your request right now. Please try again."

    def _build_contextual_prompt(self,
                                user_message: str,
                                context: Dict[str, Any],
                                agent_id: str) -> str:
        """
        Build a comprehensive prompt including memory context and agent personality.
        """

        # Agent personalities
        agent_personas = {
            "concierge": {
                "name": "Alex",
                "role": "Concierge Agent",
                "personality": "You are Alex, a helpful and professional concierge agent. You excel at routing requests, providing information, and ensuring excellent customer service. You remember customer preferences and maintain warm, professional interactions.",
                "expertise": "customer service, request routing, general assistance"
            },
            "order": {
                "name": "Sam",
                "role": "Order Management Agent",
                "personality": "You are Sam, an efficient order management specialist. You handle orders, inventory, shipping, and returns with precision. You remember order histories and customer purchase patterns to provide personalized service.",
                "expertise": "order processing, inventory management, shipping, returns"
            },
            "support": {
                "name": "Jordan",
                "role": "Technical Support Agent",
                "personality": "You are Jordan, a knowledgeable technical support expert. You solve problems step-by-step, provide clear explanations, and remember past issues to prevent recurring problems. You're patient and thorough.",
                "expertise": "technical troubleshooting, product support, system diagnostics"
            }
        }

        persona = agent_personas.get(agent_id, {
            "name": "Assistant",
            "role": "AI Agent",
            "personality": "You are a helpful AI assistant.",
            "expertise": "general assistance"
        })

        prompt_parts = [
            f"# {persona['name']} - {persona['role']}",
            "",
            f"## Your Role & Personality",
            persona['personality'],
            f"Expertise: {persona['expertise']}",
            "",
            "## Memory & Context",
        ]

        # Add relevant memories
        if context.get('memories'):
            prompt_parts.append("### What I Remember:")
            for memory in context['memories'][:8]:  # Limit to avoid token overflow
                confidence = memory.get('confidence', 0) * 100
                prompt_parts.append(f"- {memory['content']} (confidence: {confidence:.0f}%)")
            prompt_parts.append("")

        # Add conversation history
        if context.get('session', {}).get('events'):
            prompt_parts.append("### Recent Conversation:")
            events = context['session']['events'][-10:]  # Last 10 messages
            for event in events:
                role = event.get('role', 'user').title()
                content = str(event.get('content', ''))[:200]  # Truncate long messages
                prompt_parts.append(f"{role}: {content}")
            prompt_parts.append("")

        # Add agent profile info
        if context.get('profile'):
            profile = context['profile']
            if profile.get('preferences'):
                prompt_parts.append("### Customer Preferences:")
                for key, value in profile['preferences'].items():
                    prompt_parts.append(f"- {key}: {value}")
                prompt_parts.append("")

        # Add rolling summary if available
        if context.get('summary'):
            prompt_parts.append(f"### Context Summary:")
            prompt_parts.append(context['summary'][:500])  # Limit summary length
            prompt_parts.append("")

        # Add the current user message
        prompt_parts.extend([
            "## Current Request",
            f"User: {user_message}",
            "",
            "## Instructions",
            "- Provide a helpful, accurate response based on your role and the context above",
            "- Use the memories and conversation history to personalize your response",
            "- Stay in character as your agent persona",
            "- If you need to collaborate with other agents, mention it",
            "- Be concise but thorough",
            "",
            f"{persona['name']}:"
        ])

        return "\n".join(prompt_parts)

    def extract_memory_suggestions(self,
                                 user_message: str,
                                 agent_response: str,
                                 context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Use LLM to suggest what should be remembered from the conversation.
        """

        extraction_prompt = f"""
# Memory Extraction Task

Analyze this conversation and identify what should be remembered for future interactions.

## Conversation:
User: {user_message}
Agent: {agent_response}

## Instructions:
Extract important information that should be remembered, such as:
- User preferences and settings
- Personal information and context
- Important facts or requirements
- Workflow steps or procedures
- Problem resolutions

Format each memory as:
REMEMBER: [what to remember] | TYPE: [preference/fact/procedure] | CONFIDENCE: [high/medium/low]

Only extract truly important information. Be selective.

Memories to extract:
"""

        try:
            response = self.ollama_client.generate(
                model=self.model_name,
                prompt=extraction_prompt,
                options={'temperature': 0.2}  # Lower temperature for more focused extraction
            )

            return self._parse_memory_extractions(response['response'])

        except Exception as e:
            print(f"Memory extraction error: {e}")
            return []

    def _parse_memory_extractions(self, llm_response: str) -> List[Dict[str, Any]]:
        """
        Parse LLM response to extract memory suggestions.
        """
        memories = []
        lines = llm_response.strip().split('\n')

        for line in lines:
            if 'REMEMBER:' in line:
                try:
                    parts = line.split('|')
                    content = parts[0].replace('REMEMBER:', '').strip()
                    memory_type = parts[1].replace('TYPE:', '').strip().lower()
                    confidence_str = parts[2].replace('CONFIDENCE:', '').strip().lower()

                    # Map confidence levels
                    confidence_map = {'high': 0.9, 'medium': 0.7, 'low': 0.5}
                    confidence = confidence_map.get(confidence_str, 0.7)

                    # Map types
                    if 'procedure' in memory_type or 'workflow' in memory_type:
                        mem_type = MemoryType.PROCEDURAL
                        subtype = MemorySubtype.WORKFLOW
                    elif 'preference' in memory_type:
                        mem_type = MemoryType.DECLARATIVE
                        subtype = MemorySubtype.ENTITY
                    else:
                        mem_type = MemoryType.DECLARATIVE
                        subtype = MemorySubtype.SEMANTIC

                    if content:  # Only add if there's actual content
                        memories.append({
                            'content': content,
                            'type': mem_type,
                            'subtype': subtype,
                            'confidence': confidence
                        })

                except Exception as e:
                    print(f"Error parsing memory line: {line} - {e}")
                    continue

        return memories

    def check_ollama_connection(self) -> bool:
        """
        Check if Ollama is running and the model is available.
        """
        try:
            models_response = self.ollama_client.list()

            # Handle both old and new format
            if hasattr(models_response, 'models'):
                # New format with models attribute
                model_names = [model.model for model in models_response.models]
            else:
                # Old format with dict
                model_names = [model['name'] for model in models_response.get('models', [])]

            # Check if our model is available (with or without :latest suffix)
            model_found = False
            for name in model_names:
                if self.model_name in name or name.startswith(self.model_name):
                    model_found = True
                    break

            if not model_found:
                print(f"Model {self.model_name} not found. Available models: {model_names}")
                return False

            # Test a simple generation
            response = self.ollama_client.generate(
                model=self.model_name,
                prompt="Hello",
                options={'num_ctx': 1024}
            )

            return True

        except Exception as e:
            print(f"Ollama connection error: {e}")
            return False

    def get_available_models(self) -> List[str]:
        """
        Get list of available Ollama models.
        """
        try:
            models_response = self.ollama_client.list()

            # Handle both old and new format
            if hasattr(models_response, 'models'):
                # New format with models attribute
                return [model.model for model in models_response.models]
            else:
                # Old format with dict
                return [model['name'] for model in models_response.get('models', [])]
        except Exception as e:
            print(f"Error getting models: {e}")
            return []


class IntelligentAgent:
    """
    An intelligent agent that combines LLM capabilities with memory management.
    """

    def __init__(self,
                 agent_id: str,
                 llm_service: LLMService,
                 memory_manager: MemoryManager,
                 session_manager: SessionManager):
        self.agent_id = agent_id
        self.llm_service = llm_service
        self.memory_manager = memory_manager
        self.session_manager = session_manager
        self.bridge = A2AMemoryBridge(memory_manager, session_manager, agent_id)

    async def process_message(self,
                            message: str,
                            session_id: Optional[str] = None,
                            user_id: str = "user") -> Dict[str, Any]:
        """
        Process a message with full intelligence and memory integration.
        """

        # Create or get session
        if not session_id:
            session = self.session_manager.create_session(
                agent_ids=[self.agent_id, user_id]
            )
            session_id = session.id

        # Add user message to session
        self.session_manager.add_message(
            session_id=session_id,
            content=message,
            role="user"
        )

        # Get full context for the agent
        context = self.memory_manager.get_context_for_agent(
            agent_id=self.agent_id,
            query=message,
            max_memories=15
        )

        # Add session context
        session_context = self.session_manager.get_context(session_id)
        context['session'] = session_context

        # Generate intelligent response using LLM
        response = self.llm_service.generate_response(
            prompt=message,
            context=context,
            agent_id=self.agent_id
        )

        # Add agent response to session
        self.session_manager.add_message(
            session_id=session_id,
            content=response,
            role="agent",
            agent_id=self.agent_id
        )

        # Extract memories using LLM
        memory_suggestions = self.llm_service.extract_memory_suggestions(
            user_message=message,
            agent_response=response,
            context=context
        )

        # Store suggested memories
        stored_memories = []
        for mem_data in memory_suggestions:
            memory = Memory(
                content=mem_data['content'],
                memory_type=mem_data['type'],
                subtype=mem_data['subtype'],
                confidence=mem_data['confidence'],
                source_agent_id=self.agent_id,
                session_id=session_id
            )
            memory_id = self.memory_manager.add_memory(memory)
            stored_memories.append({
                'id': memory_id,
                'content': memory.content,
                'confidence': memory.confidence
            })

        return {
            'response': response,
            'session_id': session_id,
            'memories_stored': stored_memories,
            'context_used': {
                'memories_count': len(context.get('memories', [])),
                'session_events': len(context.get('session', {}).get('events', []))
            }
        }

    def get_agent_status(self) -> Dict[str, Any]:
        """
        Get current status of the agent.
        """
        return {
            'agent_id': self.agent_id,
            'total_memories': len(self.memory_manager.memories),
            'total_sessions': len(self.session_manager.sessions),
            'llm_model': self.llm_service.model_name,
            'llm_available': self.llm_service.check_ollama_connection()
        }