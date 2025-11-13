# AI Voice Agent - Copilot Instructions

## Project Overview

Real-time conversational voice AI agent connecting Twilio phone calls → LiveKit audio pipeline → Semantic Kernel orchestration → AI models. Users call a number and have voice conversations with an AI that can query external APIs.

## Architecture & Data Flow

**Call Flow**: Twilio webhook → FastAPI creates LiveKit room → TwiML connects call via SIP → LiveKit agent joins room → Audio pipeline: STT (Deepgram) → Orchestrator (Semantic Kernel) → TTS (ElevenLabs) → Caller hears response

**Key Components**:
- `main.py`: FastAPI app handles Twilio webhooks, creates rooms at `/api/twilio/incoming-call`
- `agents/restaurant_agent.py`: LiveKit agent manages real-time audio pipeline with STT/TTS
- `services/orchestrator.py`: Semantic Kernel wrapper with multi-AI-service support
- `plugins/`: Semantic Kernel plugins using `@kernel_function` decorator for tool calling
- `config/settings.py`: Pydantic settings auto-detect configured services via environment

## Configuration Pattern

**Configuration Pattern**: Multi-Service Detection: App auto-detects which AI/STT/TTS service is configured via `detect_ai_service()`, `detect_stt_service()`, `detect_tts_service()` in `settings.py`. No hardcoded service selection.

**Current LLM Integration**: Uses LiveKit's native LLM plugins (openai.LLM, openai.LLM.with_azure) directly. For full Semantic Kernel integration, would need custom LLM adapter implementing livekit.agents.llm.LLM interface that bridges to OrchestratorService.

**Environment**: All config in `.env` (never commit). Use `.env.template` as reference. Required: one AI service, LiveKit, Twilio, one STT, one TTS, Google Maps API key.

## Code Conventions

**Logging**: Use `structlog` throughout. Log context with keyword args: `logger.info("message", key=value, another=value)`

**Async**: All I/O operations are async. Use `async def` and `await` for API calls, file ops, external services.

**Type Hints**: All function signatures use type hints. Plugin parameters use `Annotated[type, "description"]` for Semantic Kernel.

**Error Handling**: Catch exceptions at boundaries (webhooks, pipelines). Log with `exc_info=True`. Return user-friendly messages via TwiML or voice.

## Critical Patterns

**Plugin Development**: Create class in `plugins/`, decorate methods with `@kernel_function(name="...", description="...")` for Semantic Kernel, OR use `@function_tool` decorator for direct LiveKit integration. Current implementation uses `@function_tool` with LiveKit's LLM plugins (OpenAI, Azure OpenAI). Function tools auto-available to AI via function calling.

**Modern LiveKit Agents SDK**: Agent inherits from `livekit.agents.Agent` with `instructions` parameter. AgentSession created with `stt=deepgram.STT()`, `llm=openai.LLM()`, `tts=elevenlabs.TTS()`, `vad=silero.VAD.load()`. Framework handles audio pipeline automatically - no manual rtc.AudioSource/AudioStream needed. Start with `await session.start(agent=agent, room=ctx.room)`.

**Agent Pipeline**: `RestaurantAgent` inherits from `livekit.agents.Agent` class with instructions → `entrypoint()` creates AgentSession with STT/LLM/TTS/VAD → `session.start(agent=agent, room=ctx.room)` launches agent → Framework automatically handles audio pipeline, user can interrupt anytime → LLM processes transcribed text → TTS synthesizes response → Audio streamed to caller.

**Conversation Context**: LiveKit Agents SDK maintains `ChatContext` internally across turns. Agent can access via session. For custom state, use RunContext with userdata.

## Extending the Application

**Add New Plugin**: 
1. Create `plugins/my_plugin.py` with `@kernel_function` decorated methods
2. Import and register in `services/orchestrator.py` initialize()
3. Plugin auto-available to AI via function calling

**Switch AI Service**: Update `.env` with new service credentials. App auto-detects on startup. No code changes needed.

**Add STT/TTS Service**: Implement in `_create_stt()` or `_create_tts()` in `agents/restaurant_agent.py`. Add to settings detection.

## Common Tasks

**Run Development Server**: `python main.py` (FastAPI on :8000)

**Run Agent Worker**: `python -m agents.restaurant_agent` (standalone LiveKit worker)

**Local Testing**: Use ngrok for Twilio webhooks: `ngrok http 8000`, then set webhook URL in Twilio console

**Add Dependencies**: Update `requirements.txt`, reinstall: `pip install -r requirements.txt`

## Important Files

- `config/settings.py`: Single source of truth for all configuration
- `services/orchestrator.py`: Bridge between LiveKit agent and Semantic Kernel
- `agents/restaurant_agent.py`: Real-time pipeline implementation (study this for audio handling)
- `chat_completion_agent_with_plugins.py`: Reference example for Semantic Kernel patterns

## Debugging

**Check Logs**: Structured logs show full context. Filter by component: `grep "OrchestratorService" logs.txt`

**Health Check**: `curl http://localhost:8000/health` shows service status

**Twilio Issues**: Check Twilio debugger console for webhook delivery status

**LiveKit Issues**: Verify room creation in LiveKit dashboard, check agent worker logs

## Voice-Specific Considerations

**Response Length**: Keep AI responses under 3-4 sentences for natural voice delivery. Configured in agent instructions.

**Barge-in Support**: STT always listening. User can interrupt agent mid-speech. Handle gracefully.

**Error Messages**: Voice-friendly error messages via `TwilioHelper.create_error_response()`. Keep simple and clear.

**Phone Numbers**: Format as E.164 in logs and responses: `+1234567890`
