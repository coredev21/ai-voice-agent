"""
Orchestrator Service Module

This service manages AI interactions using Microsoft Semantic Kernel.
It handles multi-model support, conversation context, and plugin execution.
Based on the pattern from chat_completion_agent_with_plugins.py
"""

import structlog
from typing import Optional

from semantic_kernel import Kernel
from semantic_kernel.agents import ChatCompletionAgent
from semantic_kernel.connectors.ai import FunctionChoiceBehavior
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion, OpenAIChatCompletion
from semantic_kernel.contents.chat_history import ChatHistory
from semantic_kernel.functions import KernelArguments

from config import get_settings, Settings
from config.settings import AIServiceType

logger = structlog.get_logger(__name__)


class OrchestratorService:
    """
    Orchestrator service for managing AI conversations with Semantic Kernel.
    
    This class:
    - Initializes the Semantic Kernel with the configured AI service
    - Manages conversation history for context
    - Executes plugins (tools) automatically via function calling
    - Provides a clean async interface for processing user text
    """
    
    def __init__(self, settings: Optional[Settings] = None):
        """
        Initialize the orchestrator service
        
        Args:
            settings: Application settings (uses global settings if None)
        """
        self.settings = settings or get_settings()
        self.kernel: Optional[Kernel] = None
        self.agent: Optional[ChatCompletionAgent] = None
        self.chat_history: ChatHistory = ChatHistory()
        self.service_id = "voice_agent"
        
        logger.info("Initializing OrchestratorService")
    
    async def initialize(self):
        """
        Initialize the Semantic Kernel and agent.
        Must be called before processing any text.
        """
        logger.info("Setting up Semantic Kernel")
        
        # 1. Create kernel instance
        self.kernel = Kernel()
        
        # 2. Detect and add AI service (following example pattern)
        service_type, config = self.settings.detect_ai_service()
        logger.info(f"Detected AI service: {service_type.value}")
        
        ai_service = self._create_ai_service(service_type, config)
        self.kernel.add_service(ai_service)
        
        # 3. Register plugins will be done externally via add_plugin()
        
        # 4. Configure function choice behavior for automatic plugin invocation
        settings = self.kernel.get_prompt_execution_settings_from_service_id(
            service_id=self.service_id
        )
        settings.function_choice_behavior = FunctionChoiceBehavior.Auto()
        
        # 5. Create the Chat Completion agent
        self.agent = ChatCompletionAgent(
            kernel=self.kernel,
            name=self.settings.agent_name,
            instructions=self._get_agent_instructions(service_type),
            arguments=KernelArguments(settings=settings),
        )
        
        logger.info(
            "OrchestratorService initialized",
            service_type=service_type.value,
            agent_name=self.settings.agent_name
        )
    
    def _create_ai_service(self, service_type: AIServiceType, config: dict):
        """
        Create the appropriate AI service based on service type.
        Follows the pattern from the example chat completion agent.
        
        Args:
            service_type: Type of AI service
            config: Service configuration dictionary
            
        Returns:
            AI service instance
        """
        if service_type == AIServiceType.AZURE_OPENAI:
            logger.info(
                "Creating Azure OpenAI service",
                deployment=config["deployment_name"]
            )
            return AzureChatCompletion(
                service_id=self.service_id,
                deployment_name=config["deployment_name"],
                api_key=config["api_key"],
                endpoint=config["endpoint"],
                api_version=config["api_version"]
            )
        
        elif service_type == AIServiceType.OPENAI:
            logger.info("Creating OpenAI service", model=config["ai_model_id"])
            return OpenAIChatCompletion(
                service_id=self.service_id,
                ai_model_id=config["ai_model_id"],
                api_key=config["api_key"],
                org_id=config.get("org_id")
            )
        
        elif service_type == AIServiceType.GOOGLE_AI:
            try:
                from semantic_kernel.connectors.ai.google.google_ai import GoogleAIChatCompletion
                logger.info("Creating Google AI service", model=config["ai_model_id"])
                return GoogleAIChatCompletion(
                    service_id=self.service_id,
                    ai_model_id=config["ai_model_id"],
                    api_key=config["api_key"]
                )
            except ImportError:
                raise ImportError(
                    "Google AI connector not available. "
                    "Install with: pip install semantic-kernel[google]"
                )
        
        elif service_type == AIServiceType.ANTHROPIC:
            try:
                from semantic_kernel.connectors.ai.anthropic import AnthropicChatCompletion
                logger.info("Creating Anthropic service", model=config["ai_model_id"])
                return AnthropicChatCompletion(
                    service_id=self.service_id,
                    ai_model_id=config["ai_model_id"],
                    api_key=config["api_key"]
                )
            except ImportError:
                raise ImportError(
                    "Anthropic connector not available. "
                    "Install with: pip install semantic-kernel[anthropic]"
                )
        
        else:
            raise ValueError(f"Unsupported service type: {service_type}")
    
    def _get_agent_instructions(self, service_type: AIServiceType) -> str:
        """
        Get the system instructions for the agent.
        
        Args:
            service_type: The AI service being used
            
        Returns:
            System instructions string
        """
        return f"""You are {self.settings.agent_name}, a helpful voice assistant powered by {service_type.value.replace('_', ' ').title()}.

You help users find local businesses like restaurants, shops, and services by answering their questions conversationally.

Key Guidelines:
- You are having a VOICE conversation, so keep responses concise and natural for speaking
- When users ask about finding businesses (e.g., "Find a restaurant"), use the available tools to search
- Provide clear, helpful information based on search results
- Ask clarifying questions if you need more information (e.g., location, type of cuisine)
- Be friendly and conversational
- Keep responses under 3-4 sentences when possible for voice delivery
- If you don't have enough information, politely ask for what you need

You have access to tools for searching local businesses using Google Maps.
Use them whenever users ask about finding places, businesses, or services."""
    
    def add_plugin(self, plugin_instance, plugin_name: str):
        """
        Add a plugin to the kernel.
        
        Args:
            plugin_instance: Instance of the plugin class
            plugin_name: Name to register the plugin under
        """
        if self.kernel is None:
            raise RuntimeError("Kernel not initialized. Call initialize() first.")
        
        self.kernel.add_plugin(plugin_instance, plugin_name=plugin_name)
        logger.info(f"Added plugin: {plugin_name}")
    
    async def process_text(self, text: str) -> str:
        """
        Process user text input and return the agent's response.
        This is the main method called by the voice agent.
        
        Args:
            text: User's transcribed text from STT
            
        Returns:
            Agent's text response to be sent to TTS
        """
        if self.agent is None:
            raise RuntimeError("Agent not initialized. Call initialize() first.")
        
        logger.info("Processing user text", user_text=text)
        
        # Add user message to chat history
        self.chat_history.add_user_message(text)
        
        try:
            # Invoke the agent with the current chat history
            response_text = ""
            async for response in self.agent.invoke(
                messages=self.chat_history
            ):
                # Accumulate response content
                if hasattr(response, 'content') and response.content:
                    response_text += str(response.content)
            
            # Add assistant response to chat history
            if response_text:
                self.chat_history.add_assistant_message(response_text)
                logger.info("Generated response", response_length=len(response_text))
            
            return response_text.strip()
        
        except Exception as e:
            logger.error("Error processing text", error=str(e), exc_info=True)
            return "I apologize, but I encountered an error processing your request. Could you please try again?"
    
    def clear_history(self):
        """Clear the conversation history"""
        self.chat_history = ChatHistory()
        logger.info("Conversation history cleared")
    
    def get_history_length(self) -> int:
        """Get the number of messages in conversation history"""
        return len(self.chat_history.messages) if self.chat_history else 0
