"""
Restaurant Agent Module

This module implements the LiveKit voice agent using the modern Agents SDK.
It integrates with Google Maps for business searches.

Based on LiveKit Agents SDK patterns from:
https://github.com/livekit/agents/tree/main/examples/voice_agents

TODO: Semantic Kernel Integration
- Currently uses LiveKit's built-in LLM plugins (OpenAI, etc.)
- For full Semantic Kernel integration, create a custom LLM adapter that:
  1. Implements livekit.agents.llm.LLM interface
  2. Calls OrchestratorService.process_text() internally
  3. Bridges SK's ChatHistory with LiveKit's ChatContext
"""

import warnings
# Suppress Pydantic warnings from semantic_kernel
warnings.filterwarnings('ignore', message='.*Field.*conflict with protected namespace.*')

import logging
import structlog
from datetime import datetime
from pathlib import Path
from typing import Annotated
import json

# Create logs directory
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)

# Create log filename with timestamp
log_filename = logs_dir / f"agent_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

# Configure file handler for Python logging (capture ALL logs including LiveKit, gRPC)
file_handler = logging.FileHandler(log_filename, encoding='utf-8')
file_handler.setLevel(logging.DEBUG)

# Configure console handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)

# Set up root logger to capture ALL logs (including livekit.agents, grpc, etc.)
root_logger = logging.getLogger()
root_logger.setLevel(logging.DEBUG)
root_logger.addHandler(file_handler)
root_logger.addHandler(console_handler)

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
    ],
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

# Add structlog formatter to handlers
formatter = structlog.stdlib.ProcessorFormatter(
    processor=structlog.dev.ConsoleRenderer(),
)
file_handler.setFormatter(formatter)
console_handler.setFormatter(formatter)

from livekit.agents import (
    Agent,
    JobContext,
    WorkerOptions,
    cli,
    RunContext,
)
from livekit.agents.llm import function_tool
from livekit.plugins import google, openai, silero

from config import get_settings
from plugins import GoogleMapsPlugin

logger = structlog.get_logger(__name__)
logger.info("Agent log file created", log_file=str(log_filename))


class RestaurantAgent(Agent):
    """
    Voice agent for helping users find restaurants and local businesses.
    
    This agent uses:
    - Google Cloud Speech-to-Text for STT
    - OpenAI (via LiveKit plugin) for LLM
    - Google Cloud Text-to-Speech for TTS
    - Google Maps API for business searches
    """
    
    def __init__(self):
        """Initialize the restaurant agent"""
        settings = get_settings()
        
        # Initialize with agent instructions
        super().__init__(
            instructions=f"""You are {settings.agent_name}, a helpful voice assistant that helps users find local businesses, services, and places.

Key Guidelines:
- You are having a VOICE conversation, so keep responses concise and natural for speaking
- Keep responses under 3-4 sentences when possible for voice delivery
- Be friendly and conversational
- When users ask about finding businesses or places, use the find_local_business tool
- If you need more information (like location), ask the user politely
- Provide clear, helpful information based on search results

You can help users find:
- Restaurants, cafes, and food establishments
- Shops, stores, and retail locations
- Services like banks, gyms, salons
- Entertainment venues and attractions
- Any business or place of interest""",
            tools=[
                function_tool(
                    find_local_business,
                    name="find_local_business",
                    description="Search for local businesses like restaurants, shops, or services in a specific location"
                )
            ]
        )
        
        self.settings = settings
        
        logger.info("RestaurantAgent initialized")


# Global instance of Google Maps plugin for the function tool
_google_maps_plugin = GoogleMapsPlugin()


@function_tool
async def find_local_business(
    ctx: RunContext,
    query: Annotated[str, "Type of business to search for (e.g., 'Indian restaurant', 'coffee shop')"],
    location: Annotated[str, "Location to search in (e.g., 'Wokingham', 'London')"]
) -> str:
    """
    Search for local businesses like restaurants, shops, or services in a specific location.
    
    Args:
        ctx: RunContext from LiveKit
        query: Type of business to search for
        location: Location to search in
        
    Returns:
        Information about found businesses
    """
    logger.info(
        "Tool called: find_local_business",
        query=query,
        location=location
    )
    
    # Call the Google Maps plugin
    result = await _google_maps_plugin.find_local_business(query, location)
    
    logger.info("Tool result received", result_length=len(result))
    
    return result


async def entrypoint(ctx: JobContext):
    """
    Main entry point for the LiveKit agent worker.
    
    This function:
    1. Connects to the room
    2. Detects configured STT/TTS/LLM services from settings
    3. Creates AgentSession with the services
    4. Starts the RestaurantAgent in the room
    
    Args:
        ctx: JobContext provided by LiveKit
    """
    logger.info("Starting RestaurantAgent entrypoint")
    
    await ctx.connect()
    
    settings = get_settings()
    
    # Detect which AI service is configured (for LLM)
    ai_type, ai_config = settings.detect_ai_service()
    logger.info(f"Using AI service: {ai_type.value}")
    
    # Detect which STT service is configured
    stt_type, stt_config = settings.detect_stt_service()
    logger.info(f"Using STT service: {stt_type.value}")
    
    # Detect which TTS service is configured
    tts_type, tts_config = settings.detect_tts_service()
    logger.info(f"Using TTS service: {tts_type.value}")
    
    # Create STT instance
    if stt_type.value == "google_speech":
        # Google Cloud Speech-to-Text
        credentials_info = None
        if stt_config.get("credentials_json"):
            # Parse JSON string from environment
            credentials_info = json.loads(stt_config["credentials_json"])
        
        stt_instance = google.STT(
            languages=settings.agent_language,
            credentials_info=credentials_info,
            credentials_file=stt_config.get("credentials_file")
        )
    elif stt_type.value == "deepgram":
        from livekit.plugins import deepgram
        stt_instance = deepgram.STT(
            api_key=stt_config["api_key"],
            language=settings.agent_language
        )
    else:
        raise NotImplementedError(
            f"STT service {stt_type.value} not yet implemented in agent. "
            "Currently supports: google_speech, deepgram"
        )
    
    # Create TTS instance
    if tts_type.value == "google_tts":
        # Google Cloud Text-to-Speech
        credentials_info = None
        if tts_config.get("credentials_json"):
            # Parse JSON string from environment
            credentials_info = json.loads(tts_config["credentials_json"])
        
        tts_instance = google.TTS(
            voice_name=tts_config.get("voice", "en-US-Neural2-C"),
            credentials_info=credentials_info,
            credentials_file=tts_config.get("credentials_file")
        )
    elif tts_type.value == "elevenlabs":
        from livekit.plugins import elevenlabs
        tts_instance = elevenlabs.TTS(
            api_key=tts_config["api_key"],
            voice_id=tts_config.get("voice_id", "EXAVITQu4vr4xnSDxMaL")  # Default to Rachel voice
        )
    elif tts_type.value == "openai_tts":
        # OpenAI TTS - Fast and optimized for real-time streaming
        tts_instance = openai.TTS(
            api_key=tts_config["api_key"],
            voice="alloy"  # Options: alloy, echo, fable, onyx, nova, shimmer
        )
    else:
        raise NotImplementedError(
            f"TTS service {tts_type.value} not yet implemented in agent. "
            "Currently supports: google_tts, elevenlabs, openai_tts"
        )
    
    # Create LLM instance
    # NOTE: Currently using LiveKit's OpenAI plugin directly
    # For Semantic Kernel integration, we'd need a custom LLM adapter
    if ai_type.value == "openai":
        llm_instance = openai.LLM(
            model=ai_config.get("ai_model_id", "gpt-4o-mini"),
            api_key=ai_config["api_key"]
        )
    elif ai_type.value == "azure_openai":
        # Azure OpenAI via LiveKit's OpenAI plugin
        llm_instance = openai.LLM.with_azure(
            model=ai_config.get("deployment_name", "gpt-4"),
            azure_endpoint=ai_config["endpoint"],
            azure_deployment=ai_config.get("deployment_name", "gpt-4"),
            api_key=ai_config["api_key"],
            api_version=ai_config.get("api_version", "2024-02-15-preview")
        )
    else:
        # For other AI services (Google, Anthropic), we'd need to either:
        # 1. Use their LiveKit plugins if available
        # 2. Create a custom LLM adapter
        # 3. Fall back to OpenAI for now
        logger.warning(
            f"AI service {ai_type.value} not yet implemented in agent. "
            "Falling back to OpenAI requires OPENAI_API_KEY in .env"
        )
        llm_instance = openai.LLM(model="gpt-4o-mini")
    
    # Create agent instance
    agent = RestaurantAgent()
    
    # Import AgentSession here to avoid early import issues
    from livekit.agents import AgentSession
    
    # Create AgentSession with STT, LLM, TTS, and VAD
    session = AgentSession(
        stt=stt_instance,
        llm=llm_instance,
        tts=tts_instance,
        vad=silero.VAD.load(),  # Voice Activity Detection
    )
    
    logger.info("Starting agent session in room", room_name=ctx.room.name)
    
    # Start the agent
    await session.start(agent=agent, room=ctx.room)
    
    # Send initial greeting
    await session.say(
        f"Hello! I'm your assistant {settings.agent_name}. I can help you find local businesses, services, and places. How can I assist you today?",
        allow_interruptions=True
    )
    
    logger.info("Agent session started successfully")


if __name__ == "__main__":
    """
    Run the LiveKit agent as a standalone worker.
    """
    # Load settings first to get LiveKit credentials
    from config import get_settings
    settings = get_settings()
    
    logger.info("Starting LiveKit agent worker")
    
    # Run the worker with LiveKit credentials from settings
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            api_key=settings.livekit_api_key,
            api_secret=settings.livekit_api_secret,
            ws_url=settings.livekit_url,
        )
    )
