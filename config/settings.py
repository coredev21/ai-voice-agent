"""
Configuration Management Module

This module provides centralized configuration management for the voice AI agent application.
It uses pydantic-settings for validation and type safety, similar to the pattern in the example.
"""

import os
from enum import Enum
from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AIServiceType(str, Enum):
    """Supported AI service types"""
    AZURE_OPENAI = "azure_openai"
    OPENAI = "openai"
    GOOGLE_AI = "google_ai"
    ANTHROPIC = "anthropic"


class STTServiceType(str, Enum):
    """Supported Speech-to-Text service types"""
    GOOGLE_SPEECH = "google_speech"
    DEEPGRAM = "deepgram"
    AZURE_SPEECH = "azure_speech"
    OPENAI_WHISPER = "openai_whisper"


class TTSServiceType(str, Enum):
    """Supported Text-to-Speech service types"""
    GOOGLE_TTS = "google_tts"
    ELEVENLABS = "elevenlabs"
    AZURE_SPEECH = "azure_speech"
    OPENAI_TTS = "openai_tts"


class Settings(BaseSettings):
    """
    Application settings with validation
    
    This class centralizes all configuration and validates on initialization.
    It follows the same pattern as the example chat completion agent.
    """
    
    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        case_sensitive=False,
        extra='ignore'
    )
    
    # -------------------------------------------------------------------------
    # AI Service Configuration
    # -------------------------------------------------------------------------
    azure_openai_api_key: Optional[str] = None
    azure_openai_endpoint: Optional[str] = None
    azure_openai_chat_deployment_name: Optional[str] = None
    azure_openai_api_version: str = "2024-02-15-preview"
    
    openai_api_key: Optional[str] = None
    openai_chat_model_id: str = "gpt-4"
    openai_org_id: Optional[str] = None
    
    google_ai_api_key: Optional[str] = None
    google_ai_gemini_model_id: str = "gemini-pro"
    
    anthropic_api_key: Optional[str] = None
    anthropic_chat_model_id: str = "claude-3-sonnet-20240229"
    
    # -------------------------------------------------------------------------
    # LiveKit Configuration
    # -------------------------------------------------------------------------
    livekit_url: str = Field(..., description="LiveKit server URL")
    livekit_api_key: str = Field(..., description="LiveKit API key")
    livekit_api_secret: str = Field(..., description="LiveKit API secret")
    livekit_sip_trunk_id: Optional[str] = None  # For webhook: e.g., "5004fmw3s3x"
    livekit_sip_trunk_username: Optional[str] = None  # For webhook approach (if auth enabled)
    livekit_sip_trunk_password: Optional[str] = None  # For webhook approach (if auth enabled)
    
    # -------------------------------------------------------------------------
    # Twilio Configuration
    # -------------------------------------------------------------------------
    twilio_account_sid: str = Field(..., description="Twilio account SID")
    twilio_auth_token: str = Field(..., description="Twilio auth token")
    twilio_phone_number: str = Field(..., description="Twilio phone number")
    
    # -------------------------------------------------------------------------
    # STT Configuration
    # -------------------------------------------------------------------------
    google_speech_credentials_file: Optional[str] = None
    google_speech_credentials_json: Optional[str] = None
    deepgram_api_key: Optional[str] = None
    azure_speech_key: Optional[str] = None
    azure_speech_region: Optional[str] = None
    
    # -------------------------------------------------------------------------
    # TTS Configuration
    # -------------------------------------------------------------------------
    google_tts_credentials_file: Optional[str] = None
    google_tts_credentials_json: Optional[str] = None
    google_tts_voice: Optional[str] = "en-US-Neural2-C"
    elevenlabs_api_key: Optional[str] = None
    elevenlabs_voice_id: Optional[str] = "default"
    
    # -------------------------------------------------------------------------
    # Google Maps Configuration
    # -------------------------------------------------------------------------
    google_maps_api_key: str = Field(..., description="Google Maps API key")
    
    # -------------------------------------------------------------------------
    # Application Configuration
    # -------------------------------------------------------------------------
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_debug: bool = False
    log_level: str = "INFO"
    
    agent_name: str = "Audio Pilot"
    agent_language: str = "en-US"
    conversation_timeout: int = 300
    max_conversation_turns: int = 50
    
    @field_validator('log_level')
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level"""
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        v = v.upper()
        if v not in valid_levels:
            raise ValueError(f"Log level must be one of: {valid_levels}")
        return v
    
    def detect_ai_service(self) -> tuple[AIServiceType, dict]:
        """
        Detect which AI service is configured based on available credentials.
        Returns the service type and its configuration dictionary.
        
        This follows the same pattern as the example chat completion agent.
        """
        # Check Azure OpenAI first (most common for production)
        if (self.azure_openai_api_key and 
            self.azure_openai_endpoint and 
            self.azure_openai_chat_deployment_name):
            return AIServiceType.AZURE_OPENAI, {
                "deployment_name": self.azure_openai_chat_deployment_name,
                "api_key": self.azure_openai_api_key,
                "endpoint": self.azure_openai_endpoint,
                "api_version": self.azure_openai_api_version
            }
        
        # Check OpenAI
        if self.openai_api_key:
            return AIServiceType.OPENAI, {
                "api_key": self.openai_api_key,
                "ai_model_id": self.openai_chat_model_id,
                "org_id": self.openai_org_id
            }
        
        # Check Google AI (Gemini)
        if self.google_ai_api_key:
            return AIServiceType.GOOGLE_AI, {
                "api_key": self.google_ai_api_key,
                "ai_model_id": self.google_ai_gemini_model_id
            }
        
        # Check Anthropic (Claude)
        if self.anthropic_api_key:
            return AIServiceType.ANTHROPIC, {
                "api_key": self.anthropic_api_key,
                "ai_model_id": self.anthropic_chat_model_id
            }
        
        raise ValueError(
            "No AI service configured. Please set credentials for one of: "
            "Azure OpenAI, OpenAI, Google AI, or Anthropic in your .env file"
        )
    
    def detect_stt_service(self) -> tuple[STTServiceType, dict]:
        """Detect and return configured STT service"""
        # Check Google Cloud Speech first
        if self.google_speech_credentials_file or self.google_speech_credentials_json:
            return STTServiceType.GOOGLE_SPEECH, {
                "credentials_file": self.google_speech_credentials_file,
                "credentials_json": self.google_speech_credentials_json
            }
        
        if self.deepgram_api_key:
            return STTServiceType.DEEPGRAM, {
                "api_key": self.deepgram_api_key
            }
        
        if self.azure_speech_key and self.azure_speech_region:
            return STTServiceType.AZURE_SPEECH, {
                "api_key": self.azure_speech_key,
                "region": self.azure_speech_region
            }
        
        if self.openai_api_key:
            return STTServiceType.OPENAI_WHISPER, {
                "api_key": self.openai_api_key
            }
        
        raise ValueError(
            "No STT service configured. Please set credentials for one of: "
            "Google Cloud Speech, Deepgram, Azure Speech, or OpenAI in your .env file"
        )
    
    def detect_tts_service(self) -> tuple[TTSServiceType, dict]:
        """Detect and return configured TTS service"""
        # Check Google Cloud TTS first
        if self.google_tts_credentials_file or self.google_tts_credentials_json:
            return TTSServiceType.GOOGLE_TTS, {
                "credentials_file": self.google_tts_credentials_file,
                "credentials_json": self.google_tts_credentials_json,
                "voice": self.google_tts_voice
            }
        
        if self.elevenlabs_api_key:
            return TTSServiceType.ELEVENLABS, {
                "api_key": self.elevenlabs_api_key,
                "voice_id": self.elevenlabs_voice_id
            }
        
        if self.azure_speech_key and self.azure_speech_region:
            return TTSServiceType.AZURE_SPEECH, {
                "api_key": self.azure_speech_key,
                "region": self.azure_speech_region
            }
        
        if self.openai_api_key:
            return TTSServiceType.OPENAI_TTS, {
                "api_key": self.openai_api_key
            }
        
        raise ValueError(
            "No TTS service configured. Please set credentials for one of: "
            "Google Cloud TTS, ElevenLabs, Azure Speech, or OpenAI in your .env file"
        )


# Global settings instance
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """
    Get or create the global settings instance.
    This ensures settings are loaded only once.
    """
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
