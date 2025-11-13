"""
LiveKit Manager Utility

This module provides utilities for managing LiveKit rooms and tokens.
"""

import structlog
import aiohttp
from typing import Optional
from livekit.api import AccessToken, VideoGrants
from livekit.api.room_service import RoomService, CreateRoomRequest, DeleteRoomRequest

from config import get_settings

logger = structlog.get_logger(__name__)


class LiveKitManager:
    """Manager for LiveKit room and token operations"""
    
    def __init__(self):
        """Initialize the LiveKit manager"""
        self.settings = get_settings()
        self.api_key = self.settings.livekit_api_key
        self.api_secret = self.settings.livekit_api_secret
        self.url = self.settings.livekit_url
        self.sip_trunk_id = self.settings.livekit_sip_trunk_id  # Optional SIP trunk ID
        self._session: Optional[aiohttp.ClientSession] = None
    
    def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session"""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def create_room(self, room_name: str) -> dict:
        """
        Create a new LiveKit room.
        
        Args:
            room_name: Unique name for the room
            
        Returns:
            Room information dictionary
        """
        logger.info("Creating LiveKit room", room_name=room_name)
        
        try:
            # Create room API client
            session = self._get_session()
            room_service = RoomService(
                session,
                self.url,
                self.api_key,
                self.api_secret
            )
            
            # Create the room
            room = await room_service.create_room(
                CreateRoomRequest(
                    name=room_name,
                    empty_timeout=300,  # Room closes after 5 minutes of being empty
                    max_participants=2   # Agent + 1 caller
                )
            )
            
            logger.info(
                "LiveKit room created",
                room_name=room.name,
                room_sid=room.sid
            )
            
            return {
                "name": room.name,
                "sid": room.sid,
                "url": self.url
            }
        
        except Exception as e:
            logger.error(
                "Error creating LiveKit room",
                room_name=room_name,
                error=str(e),
                exc_info=True
            )
            raise
    
    def generate_token(
        self,
        room_name: str,
        participant_identity: str,
        participant_name: Optional[str] = None
    ) -> str:
        """
        Generate an access token for a participant to join a room.
        
        Args:
            room_name: Name of the room
            participant_identity: Unique identity for the participant
            participant_name: Display name for the participant
            
        Returns:
            JWT token string
        """
        logger.info(
            "Generating LiveKit token",
            room_name=room_name,
            participant_identity=participant_identity
        )
        
        try:
            token = AccessToken(self.api_key, self.api_secret)
            token.with_identity(participant_identity)
            token.with_name(participant_name or participant_identity)
            token.with_grants(
                VideoGrants(
                    room_join=True,
                    room=room_name,
                )
            )
            
            jwt_token = token.to_jwt()
            logger.info("LiveKit token generated")
            
            return jwt_token
        
        except Exception as e:
            logger.error(
                "Error generating LiveKit token",
                error=str(e),
                exc_info=True
            )
            raise
    
    async def delete_room(self, room_name: str):
        """
        Delete a LiveKit room.
        
        Args:
            room_name: Name of the room to delete
        """
        logger.info("Deleting LiveKit room", room_name=room_name)
        
        try:
            session = self._get_session()
            room_service = RoomService(
                session,
                self.url,
                self.api_key,
                self.api_secret
            )
            
            await room_service.delete_room(
                DeleteRoomRequest(room=room_name)
            )
            
            logger.info("LiveKit room deleted", room_name=room_name)
        
        except Exception as e:
            logger.error(
                "Error deleting LiveKit room",
                room_name=room_name,
                error=str(e),
                exc_info=True
            )
            # Don't raise - room deletion is not critical
    
    def get_sip_uri(self, room_name: str, token: str = None, phone_number: str = None) -> str:
        """
        Generate a SIP URI for connecting a phone call to a LiveKit room.
        
        For webhook approach with SIP trunk:
          sip:+phone_number@{sip_trunk_id}.sip.livekit.cloud
        
        For direct approach with token:
          sip:room_name@hostname;transport=udp?access_token=token
        
        Args:
            room_name: Name of the room
            token: Access token for the room (optional, for direct approach)
            phone_number: Phone number to use in SIP URI (optional, for trunk approach)
            
        Returns:
            SIP URI string
        """
        # Determine SIP endpoint
        if self.sip_trunk_id:
            # Use configured SIP trunk ID (e.g., "5004fmw3s3x")
            sip_endpoint = f"{self.sip_trunk_id}.sip.livekit.cloud"
            logger.info("Using configured SIP trunk", trunk_id=self.sip_trunk_id, endpoint=sip_endpoint)
        else:
            # Fallback: Try to extract from WebSocket URL
            hostname = self.url.replace("wss://", "").replace("ws://", "").split("/")[0]
            if ".livekit.cloud" in hostname:
                project_id = hostname.split(".")[0]
                sip_endpoint = f"{project_id}.sip.livekit.cloud"
                logger.warning(
                    "No SIP trunk ID configured, using project ID",
                    project_id=project_id,
                    note="Set LIVEKIT_SIP_TRUNK_ID in .env for correct endpoint"
                )
            else:
                sip_endpoint = hostname
        
        # If phone_number provided, use SIP trunk format (for webhook with auth)
        if phone_number:
            # Format: sip:+phone@sip_endpoint
            sip_uri = f"sip:{phone_number}@{sip_endpoint}"
            logger.info("Generated SIP URI for trunk", phone=phone_number, endpoint=sip_endpoint)
        elif token:
            # Format with token (direct approach - not recommended for production)
            sip_uri = f"sip:{room_name}@{sip_endpoint};transport=udp?access_token={token}"
            logger.info("Generated SIP URI with token", room_name=room_name)
        else:
            # Minimal format
            sip_uri = f"sip:{room_name}@{sip_endpoint}"
            logger.info("Generated basic SIP URI", room_name=room_name)
        
        return sip_uri
