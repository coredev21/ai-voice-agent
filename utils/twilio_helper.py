"""
Twilio Helper Utility

This module provides utilities for working with Twilio, particularly for generating TwiML.
"""

import structlog
from twilio.twiml.voice_response import VoiceResponse, Connect, Stream

logger = structlog.get_logger(__name__)


class TwilioHelper:
    """Helper class for Twilio operations"""
    
    @staticmethod
    def create_connect_response(
        sip_uri: str, 
        caller_id: str,
        sip_username: str = None,
        sip_password: str = None
    ) -> str:
        """
        Create a TwiML response that connects the call to a SIP endpoint.
        
        Args:
            sip_uri: SIP URI to connect to (LiveKit room)
            caller_id: Caller's phone number
            sip_username: SIP authentication username (optional)
            sip_password: SIP authentication password (optional)
            
        Returns:
            TwiML XML string
        """
        logger.info("Creating Twilio connect response", caller_id=caller_id)
        
        try:
            response = VoiceResponse()
            
            # Add a dial instruction to connect to the SIP endpoint
            dial = response.dial()
            
            # If SIP credentials provided, use authenticated SIP
            if sip_username and sip_password:
                dial.sip(sip_uri, username=sip_username, password=sip_password)
                logger.info("TwiML response created with SIP authentication")
            else:
                dial.sip(sip_uri)
                logger.info("TwiML response created without SIP authentication")
            
            twiml = str(response)
            
            return twiml
        
        except Exception as e:
            logger.error("Error creating TwiML response", error=str(e), exc_info=True)
            raise
    
    @staticmethod
    def create_error_response(message: str = "We're sorry, but we're experiencing technical difficulties.") -> str:
        """
        Create a TwiML response for error cases.
        
        Args:
            message: Error message to speak to the caller
            
        Returns:
            TwiML XML string
        """
        logger.info("Creating error response")
        
        response = VoiceResponse()
        response.say(message)
        response.hangup()
        
        return str(response)
    
    @staticmethod
    def create_websocket_stream_response(websocket_url: str) -> str:
        """
        Create a TwiML response that streams audio to a WebSocket.
        This is an alternative to SIP for some use cases.
        
        Args:
            websocket_url: WebSocket URL to stream audio to
            
        Returns:
            TwiML XML string
        """
        logger.info("Creating WebSocket stream response")
        
        response = VoiceResponse()
        connect = Connect()
        stream = Stream(url=websocket_url)
        connect.append(stream)
        response.append(connect)
        
        return str(response)
    
    @staticmethod
    def extract_call_info(request_form: dict) -> dict:
        """
        Extract useful information from Twilio webhook request.
        
        Args:
            request_form: Form data from Twilio webhook
            
        Returns:
            Dictionary with extracted call information
        """
        return {
            "call_sid": request_form.get("CallSid"),
            "from_number": request_form.get("From"),
            "to_number": request_form.get("To"),
            "call_status": request_form.get("CallStatus"),
            "direction": request_form.get("Direction"),
            "caller_city": request_form.get("CallerCity"),
            "caller_state": request_form.get("CallerState"),
            "caller_country": request_form.get("CallerCountry"),
        }
