"""
FastAPI Application - Main Entry Point

This is the main FastAPI application that handles Twilio webhooks
and manages LiveKit room creation for voice calls.
"""

import uuid
import structlog
import logging
from datetime import datetime
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Form, Request, Response, HTTPException
from fastapi.responses import PlainTextResponse
import uvicorn

from config import get_settings
from utils import LiveKitManager, TwilioHelper

# Create logs directory
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)

# Create log filename with timestamp
log_filename = logs_dir / f"webhook_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

# Configure file handler for Python logging (capture ALL logs)
file_handler = logging.FileHandler(log_filename, encoding='utf-8')
file_handler.setLevel(logging.DEBUG)

# Configure console handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)

# Set up root logger to capture ALL logs (including uvicorn, fastapi)
root_logger = logging.getLogger()
root_logger.setLevel(logging.DEBUG)
root_logger.addHandler(file_handler)
root_logger.addHandler(console_handler)

# Configure structured logging with BOTH console and file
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

logger = structlog.get_logger(__name__)
logger.info("Webhook log file created", log_file=str(log_filename))


# Global instances
livekit_manager: Optional[LiveKitManager] = None
settings = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for FastAPI.
    Handles startup and shutdown events.
    """
    # Startup
    global livekit_manager, settings
    
    logger.info("Starting up application")
    
    # Load settings
    settings = get_settings()
    logger.info(
        "Settings loaded",
        app_host=settings.app_host,
        app_port=settings.app_port,
        log_level=settings.log_level
    )
    
    # Initialize LiveKit manager
    livekit_manager = LiveKitManager()
    logger.info("LiveKit manager initialized")
    
    yield
    
    # Shutdown
    logger.info("Shutting down application")


# Create FastAPI app
app = FastAPI(
    title="Voice AI Agent API",
    description="Real-time conversational voice AI agent using Twilio, LiveKit, and Semantic Kernel",
    version="1.0.0",
    lifespan=lifespan
)


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Voice AI Agent",
        "version": "1.0.0"
    }


@app.get("/health")
async def health():
    """Detailed health check"""
    return {
        "status": "healthy",
        "livekit": "configured" if livekit_manager else "not configured",
        "settings_loaded": settings is not None
    }


@app.post("/api/twilio/incoming-call")
async def handle_incoming_call(
    request: Request,
    CallSid: str = Form(...),
    From: str = Form(...),
    To: str = Form(...),
    CallStatus: str = Form(None),
):
    """
    Twilio webhook endpoint for incoming calls.
    
    This endpoint:
    1. Receives the Twilio webhook when a call comes in
    2. Creates a new LiveKit room
    3. Generates a SIP URI for connecting to the room
    4. Returns TwiML to connect the call to LiveKit
    5. Starts a LiveKit agent worker for the room (in background)
    
    Args:
        request: FastAPI request object
        CallSid: Twilio call SID
        From: Caller's phone number
        To: Called phone number (your Twilio number)
        CallStatus: Status of the call
        
    Returns:
        TwiML response to connect the call to LiveKit
    """
    logger.info(
        "Incoming call",
        call_sid=CallSid,
        from_number=From,
        to_number=To,
        status=CallStatus
    )
    
    try:
        # Extract call information
        form_data = await request.form()
        call_info = TwilioHelper.extract_call_info(dict(form_data))
        
        # Generate unique room name for this call
        room_name = f"call-{uuid.uuid4().hex[:12]}"
        
        # Create LiveKit room
        room_info = await livekit_manager.create_room(room_name)
        
        logger.info(
            "Created LiveKit room for call",
            call_sid=CallSid,
            room_name=room_name,
            room_sid=room_info["sid"]
        )
        
        # Generate SIP URI using the phone number (not room name)
        # This matches the TwiML Bin approach which uses the phone number in SIP URI
        # LiveKit's dispatch rule will create the room based on the caller
        sip_uri = livekit_manager.get_sip_uri(
            room_name=room_name,
            phone_number=To  # Use the Twilio number (To), not caller (From)
        )
        
        # Note: Agent worker joins automatically when run as separate process
        # Start agent worker with: python -m agents.restaurant_agent
        
        # Create TwiML response to connect call to LiveKit
        # No SIP authentication needed (trunk configured without auth)
        twiml = TwilioHelper.create_connect_response(
            sip_uri=sip_uri,
            caller_id=From
            # No username/password - trunk has no auth
        )
        
        logger.info(
            "Returning TwiML response",
            call_sid=CallSid,
            room_name=room_name
        )
        
        return Response(content=twiml, media_type="application/xml")
    
    except Exception as e:
        logger.error(
            "Error handling incoming call",
            call_sid=CallSid,
            error=str(e),
            exc_info=True
        )
        
        # Return error TwiML
        error_twiml = TwilioHelper.create_error_response(
            "We're sorry, but we're experiencing technical difficulties. Please try again later."
        )
        return Response(content=error_twiml, media_type="application/xml")


async def _start_agent_worker(room_name: str):
    """
    Start a LiveKit agent worker to join the room.
    This runs in the background after returning the TwiML response.
    
    In a production environment, you would typically:
    - Use a message queue (RabbitMQ, Redis, etc.) to dispatch jobs
    - Run separate worker processes for agents
    - Use LiveKit's built-in agent dispatch
    
    For this implementation, we're using a simple approach.
    
    Args:
        room_name: Name of the LiveKit room to join
    """
    logger.info(
        "Agent dispatch not implemented - run agent worker separately",
        room_name=room_name,
        note="Start with: python -m agents.restaurant_agent"
    )
    
    # NOTE: The agent worker must be run as a SEPARATE PROCESS
    # 
    # To start the agent worker, run in a separate terminal:
    #   python -m agents.restaurant_agent
    #
    # The worker will:
    # 1. Connect to LiveKit Cloud
    # 2. Listen for new rooms
    # 3. Automatically join rooms and handle conversations
    #
    # This webhook only creates the room and returns TwiML.
    # The agent worker joins automatically when it detects the new room.


@app.post("/api/twilio/call-status")
async def handle_call_status(
    request: Request,
    CallSid: str = Form(...),
    CallStatus: str = Form(...),
):
    """
    Twilio webhook endpoint for call status updates.
    
    Args:
        request: FastAPI request object
        CallSid: Twilio call SID
        CallStatus: Updated call status
        
    Returns:
        Empty response
    """
    logger.info(
        "Call status update",
        call_sid=CallSid,
        status=CallStatus
    )
    
    # Handle call completion
    if CallStatus in ["completed", "failed", "busy", "no-answer"]:
        logger.info(
            "Call ended",
            call_sid=CallSid,
            final_status=CallStatus
        )
        
        # Clean up resources if needed
        # (LiveKit rooms will auto-close based on empty_timeout)
    
    return Response(status_code=200)


@app.get("/api/rooms")
async def list_rooms():
    """
    List active LiveKit rooms.
    Useful for debugging and monitoring.
    
    Returns:
        List of active rooms
    """
    try:
        # This would require implementing room listing in LiveKitManager
        return {
            "status": "success",
            "message": "Room listing not yet implemented"
        }
    except Exception as e:
        logger.error("Error listing rooms", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/rooms/{room_name}")
async def delete_room(room_name: str):
    """
    Delete a LiveKit room.
    Useful for cleanup and testing.
    
    Args:
        room_name: Name of the room to delete
        
    Returns:
        Success message
    """
    try:
        await livekit_manager.delete_room(room_name)
        return {
            "status": "success",
            "message": f"Room {room_name} deleted"
        }
    except Exception as e:
        logger.error(
            "Error deleting room",
            room_name=room_name,
            error=str(e)
        )
        raise HTTPException(status_code=500, detail=str(e))


def main():
    """
    Run the FastAPI application.
    """
    settings = get_settings()
    
    logger.info(
        "Starting FastAPI server",
        host=settings.app_host,
        port=settings.app_port,
        debug=settings.app_debug
    )
    
    uvicorn.run(
        "main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_debug,
        log_level=settings.log_level.lower()
    )


if __name__ == "__main__":
    main()
