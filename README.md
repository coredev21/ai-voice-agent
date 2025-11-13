# Real-Time Voice AI Agent 🎙️

Production-ready voice AI agent that connects phone calls to AI models via LiveKit's real-time audio pipeline. Call a number, have natural conversations, and get AI-powered information lookup.

## 🎯 What This Does

Users call a phone number → AI answers and has natural voice conversations → AI can query external APIs (like Google Maps) → Responds with real-time information via voice.

**Example Conversation:**
- User: "Find an Indian restaurant in Wokingham"
- AI: *Searches Google Maps* → "I found 3 great options: Spice Lounge on Market Street..."

### Key Features

- ✅ **Natural Voice Conversations** - Real-time audio with interruption support
- ✅ **Function Calling** - AI can query external APIs (Google Maps included)
- ✅ **Multi-Provider Support** - OpenAI or Azure OpenAI for LLM
- ✅ **Free STT Option** - Google Cloud Speech (60 min/month free tier)
- ✅ **Fast TTS** - OpenAI Text-to-Speech optimized for real-time
- ✅ **Production Ready** - Two-process architecture, structured logging

## 🏗️ Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐     ┌──────────────┐
│   Twilio    │────▶│   FastAPI    │────▶│   LiveKit   │────▶│    Agent     │
│ Phone Call  │     │   Webhook    │     │  SIP Trunk  │     │  (STT/LLM/   │
└─────────────┘     └──────────────┘     └─────────────┘     │   TTS/VAD)   │
                                                               └──────┬───────┘
                                                                      │
                                                               ┌──────▼───────┐
                                                               │  Function    │
                                                               │  Tools       │
                                                               │ (Google Maps)│
                                                               └──────────────┘
```

**Two-Process System:**
1. **Webhook Server** (`main.py`) - Handles Twilio webhooks, creates LiveKit rooms
2. **Agent Worker** (`agents/restaurant_agent.py`) - Joins rooms, manages audio pipeline

**Audio Pipeline:**
- **STT** (Speech-to-Text): Google Cloud Speech
- **LLM** (AI Model): OpenAI or Azure OpenAI  
- **TTS** (Text-to-Speech): OpenAI TTS
- **VAD** (Voice Activity Detection): Silero (for interruption support)

### Project Structure

```
ai_voice/
├── main.py                        # FastAPI webhook server
├── agents/
│   └── restaurant_agent.py       # LiveKit agent with audio pipeline
├── config/
│   └── settings.py               # Auto-detect configured services
├── plugins/
│   └── google_maps_plugin.py     # Google Maps function tool
├── services/
│   └── orchestrator.py           # Semantic Kernel wrapper (unused currently)
├── utils/
│   ├── livekit_manager.py        # LiveKit room management
│   └── twilio_helper.py          # TwiML response generation
├── .env.template                  # Configuration template
└── requirements.txt               # Dependencies
```

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- [Twilio Account](https://www.twilio.com/) + Phone Number
- [LiveKit Cloud Account](https://cloud.livekit.io/)
- [Google Cloud Account](https://console.cloud.google.com/) (for STT - free tier available)
- [OpenAI API Key](https://platform.openai.com/) OR [Azure OpenAI](https://azure.microsoft.com/en-us/products/ai-services/openai-service)
- [Google Maps API Key](https://developers.google.com/maps/documentation/javascript/get-api-key)

### Installation

1. **Clone and Install**
   ```bash
   git clone <your-repo>
   cd ai_voice
   python -m venv venv
   venv\Scripts\activate  # Windows
   # source venv/bin/activate  # Mac/Linux
   pip install -r requirements.txt
   ```

2. **Configure Environment**
   ```bash
   cp .env.template .env
   # Edit .env with your credentials
   ```

3. **Setup Google Cloud Speech-to-Text** (Free Tier!)
   
   a. Go to [Google Cloud Console](https://console.cloud.google.com/)
   
   b. Create new project or select existing
   
   c. Enable APIs:
      - [Cloud Speech-to-Text API](https://console.cloud.google.com/apis/library/speech.googleapis.com)
   
   d. Create Service Account:
      - Go to [Credentials](https://console.cloud.google.com/apis/credentials)
      - Click "Create Credentials" → "Service Account"
      - Grant "Cloud Speech Client" role
      - Click "Keys" → "Add Key" → "JSON"
      - Save the JSON file
   
   e. Add to `.env`:
      ```bash
      # Option 1: Use file path
      GOOGLE_SPEECH_CREDENTIALS_FILE=C:\path\to\service-account-key.json
      
      # Option 2: Use JSON string (recommended for deployment)
      GOOGLE_SPEECH_CREDENTIALS_JSON={"type":"service_account","project_id":"..."}
      ```

4. **Setup LiveKit SIP Trunk** (Required for phone calls!)

   LiveKit needs a SIP trunk to receive calls from Twilio.

   a. **Create Inbound Trunk** in [LiveKit Dashboard](https://cloud.livekit.io/projects/p_/telephony/config):
      - Click "Create new" → "Trunk" → "Inbound"
      - JSON editor:
        ```json
        {
          "name": "Twilio Inbound Trunk",
          "auth_username": "your_sip_username",
          "auth_password": "your_strong_password",
          "numbers": ["+15105550123"]
        }
        ```
      - **Save username/password** - you'll need them for Twilio!

   b. **Create Dispatch Rule** in LiveKit Dashboard:
      - Click "Create new" → "Dispatch rule"
      - JSON editor:
        ```json
        {
          "name": "Individual Caller Rooms",
          "rule": {
            "dispatchRuleIndividual": {
              "roomPrefix": "call-"
            }
          }
        }
        ```

   c. **Get SIP Endpoint** from LiveKit Dashboard (shown as "SIP URI"):
      - Format: `sip:xxxxx.sip.livekit.cloud`
      - Remove `sip:` prefix → `xxxxx.sip.livekit.cloud`

5. **Configure Twilio**

   a. **Create TwiML Bin** at [Twilio Console](https://console.twilio.com/us1/develop/twiml-bins/twiml-bins):
      ```xml
      <?xml version="1.0" encoding="UTF-8"?>
      <Response>
        <Dial>
          <Sip username="your_sip_username" password="your_strong_password">
            sip:+15105550123@xxxxx.sip.livekit.cloud
          </Sip>
        </Dial>
      </Response>
      ```
      Replace:
      - `your_sip_username` / `your_strong_password` - From LiveKit trunk (step 4a)
      - `+15105550123` - Your Twilio phone number
      - `xxxxx.sip.livekit.cloud` - Your LiveKit SIP endpoint (step 4c)

   b. **Point Phone Number** to TwiML Bin:
      - Go to [Phone Numbers](https://console.twilio.com/us1/develop/phone-numbers/manage/incoming)
      - Click your number
      - "Voice Configuration" → "A call comes in" → Select your TwiML Bin
      - Save

6. **Run the Application**

   Open **two terminals**:

   **Terminal 1** - Webhook Server:
   ```bash
   python main.py
   ```

   **Terminal 2** - Agent Worker:
   ```bash
   python -m agents.restaurant_agent dev
   ```

7. **Test!**

   Call your Twilio phone number. You should hear:
   > "Hello! I'm your restaurant assistant. How can I help you today?"

## 📝 Configuration

### Supported Services

| Component | Service | Status | Notes |
|-----------|---------|--------|-------|
| **LLM** | OpenAI | ✅ Tested | `gpt-4o-mini` recommended |
| | Azure OpenAI | ✅ Tested | Requires deployment name |
| **STT** | Google Cloud Speech | ✅ Tested | **Free tier** (60 min/month) |
| | Deepgram | ⚠️ Coded | Requires paid API key |
| **TTS** | OpenAI TTS | ✅ Tested | **Recommended** (fast, ~$0.015/1000 calls) |
| | Google Cloud TTS | ⚠️ Too Slow | Works but causes choppy audio |
| | ElevenLabs | ⚠️ Coded | Requires paid API key |

### Environment Variables

See `.env.template` for complete reference. Minimum required:

```bash
# AI Service (choose one)
OPENAI_API_KEY=sk-proj-xxxxx
# OR
AZURE_OPENAI_API_KEY=xxxxx
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_CHAT_DEPLOYMENT_NAME=gpt-4

# LiveKit
LIVEKIT_URL=wss://your-instance.livekit.cloud
LIVEKIT_API_KEY=xxxxx
LIVEKIT_API_SECRET=xxxxx

# Twilio
TWILIO_ACCOUNT_SID=xxxxx
TWILIO_AUTH_TOKEN=xxxxx
TWILIO_PHONE_NUMBER=+15105550123

# STT (Google Cloud - FREE!)
GOOGLE_SPEECH_CREDENTIALS_JSON={"type":"service_account",...}

# TTS (OpenAI - Fast!)
OPENAI_API_KEY=sk-proj-xxxxx  # Same as above if using OpenAI

# Google Maps
GOOGLE_MAPS_API_KEY=xxxxx
```

### OpenAI TTS Voice Options

Change voice in `agents/restaurant_agent.py` (line ~201):

```python
tts_instance = openai.TTS(
    api_key=tts_config["api_key"],
    voice="nova"  # alloy, echo, fable, onyx, nova, shimmer
)
```

[Voice samples](https://platform.openai.com/docs/guides/text-to-speech/voice-options)

## 🔧 Extending the Agent

### Add New Function Tools

1. **Create Plugin** (`plugins/my_plugin.py`):
   ```python
   from typing import Annotated
   from livekit.agents.llm import function_tool
   from livekit.agents import RunContext
   
   @function_tool
   async def my_function(
       ctx: RunContext,
       query: Annotated[str, "What to search for"]
   ) -> str:
       """Description of what this function does"""
       # Your logic here
       return "Result"
   ```

2. **Register in Agent** (`agents/restaurant_agent.py`):
   ```python
   from plugins.my_plugin import my_function
   
   class RestaurantAgent(Agent):
       def __init__(self):
           super().__init__(
               instructions="...",
               tools=[
                   function_tool(find_local_business, ...),
                   function_tool(my_function, ...)  # Add here
               ]
           )
   ```

### Switch AI Provider

Just update `.env` with new credentials. Settings auto-detect on startup:

```bash
# Switch from OpenAI to Azure OpenAI
# OPENAI_API_KEY=xxxxx  # Comment out
AZURE_OPENAI_API_KEY=xxxxx  # Add these
AZURE_OPENAI_ENDPOINT=https://xxx.openai.azure.com/
AZURE_OPENAI_CHAT_DEPLOYMENT_NAME=gpt-4
```

No code changes needed!

## 🐛 Troubleshooting

### Call connects but no audio / disconnects immediately

**Cause**: LiveKit SIP trunk not configured

**Fix**: Complete Setup Step 4-5 above (SIP trunk + TwiML Bin)

**Verify**: Check [LiveKit Dashboard](https://cloud.livekit.io/projects/p_/telephony/config) shows:
- 1+ Inbound Trunk
- 1+ Dispatch Rule

### Voice is choppy / cuts out

**Cause**: TTS too slow (likely Google Cloud TTS)

**Fix**: Switch to OpenAI TTS:
1. Add `OPENAI_API_KEY` to `.env`
2. Comment out `GOOGLE_TTS_CREDENTIALS_JSON`
3. Restart agent worker

**Check Logs**: Should show `Using TTS service: openai_tts`

### "No STT/TTS service configured" error

**Cause**: Missing credentials in `.env`

**Fix**: Verify `.env` has one of:
- `GOOGLE_SPEECH_CREDENTIALS_JSON` (for STT)
- `OPENAI_API_KEY` (for TTS)

### Agent worker not connecting

**Cause**: Missing LiveKit credentials

**Fix**: Check `.env` has:
```bash
LIVEKIT_URL=wss://...
LIVEKIT_API_KEY=...
LIVEKIT_API_SECRET=...
```

### Import errors / missing modules

**Cause**: Dependencies not installed

**Fix**:
```bash
pip install -r requirements.txt
```

## 📊 Monitoring

### Logs

- **File**: `logs/voice_agent_YYYYMMDD_HHMMSS.log`
- **Console**: Both terminals show structured logs

**Key Log Messages:**
```
Using AI service: openai
Using STT service: google_speech  
Using TTS service: openai_tts
Agent session started successfully
```

### LiveKit Dashboard

Monitor real-time calls: [LiveKit Dashboard](https://cloud.livekit.io/projects/p_/telephony/calls)

- View active calls
- See call duration
- Check error logs
- Monitor agent connections

### Twilio Console

Check webhook delivery: [Twilio Debugger](https://console.twilio.com/us1/monitor/logs/debugger)

## 🎓 How It Works

### Call Flow Explained

1. **User dials Twilio number** → Twilio receives call
2. **Twilio looks up TwiML Bin** → Sees `<Sip>` dial instruction
3. **Twilio dials LiveKit SIP endpoint** → Uses credentials from TwiML
4. **LiveKit receives SIP call** → Authenticates via Inbound Trunk
5. **LiveKit applies Dispatch Rule** → Creates room `call-{phone_number}_{id}`
6. **Agent Worker sees room created** → Joins room automatically
7. **Agent starts session** → Initializes STT/LLM/TTS/VAD pipeline
8. **User speaks** → Google STT transcribes
9. **AI processes** → OpenAI LLM generates response (can call functions)
10. **Agent responds** → OpenAI TTS synthesizes speech
11. **User hears** → Audio streamed via LiveKit → Twilio → Phone

### Two-Process Architecture

**Why separate processes?**

- **Webhook Server** - Handles HTTP requests (ephemeral, stateless)
- **Agent Worker** - Maintains persistent WebSocket connections to LiveKit

**Communication**: Via LiveKit Cloud (not direct). Webhook creates room → Worker joins room.

## 💰 Cost Estimate

Based on typical restaurant assistant usage:

| Service | Cost | Notes |
|---------|------|-------|
| Google Cloud STT | **FREE** | 60 min/month free tier, then $0.006/15sec |
| OpenAI TTS | **$0.015/1M chars** | Avg 1000 chars/call = $0.000015/call |
| OpenAI LLM | **$0.15/1M tokens** | Avg 1000 tokens/call = $0.00015/call |
| Google Maps API | **FREE** | $200/month free credit |
| LiveKit | **FREE** | Free tier: 50 concurrent connections |
| Twilio | **$1/month + $0.013/min** | Phone rental + per-minute calling |

**Example**: 1,000 calls/month (~3 min avg):
- STT: $0 (within free tier)
- TTS: $0.015
- LLM: $0.15
- Google Maps: $0
- LiveKit: $0
- Twilio: $1 + $39 = **~$40/month**

## 🔗 Resources

- [LiveKit Agents SDK](https://github.com/livekit/agents)
- [LiveKit SIP Documentation](https://docs.livekit.io/sip/)
- [Twilio Voice](https://www.twilio.com/docs/voice)
- [Google Cloud Speech-to-Text](https://cloud.google.com/speech-to-text)
- [OpenAI API](https://platform.openai.com/docs/)
