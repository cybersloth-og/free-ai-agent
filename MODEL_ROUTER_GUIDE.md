# Model Router Guide

This document explains the model router skill that maps user request tags to appropriate NVIDIA NIM / LLM endpoints.

## Overview

The model router is a Hermes skill that parses user messages for embedded tags, looks up the corresponding NIM model, and forwards the request to the correct endpoint. This allows dynamic model selection based on the task type.

## File Structure

```
free-ai-agent/
├── agent.py              # Main agent script
├── config.json           # Configuration file
├── requirements.txt      # Python dependencies
├── MODEL_ROUTER_GUIDE.md # This guide
├── model_router.py       # Router implementation
├── model_map.json        # Tag-to-model mappings
└── SKILL.md              # Skill metadata
```

## model_map.json

The model mapping file defines which NIM model endpoint to use for each task tag:

```json
{
  "text-chat": "nvidia/nemotron-3.5-lightning-30b-a3b",
  "image-ocr": "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
  "image-caption": "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
  "audio-stt": "openai/whisper-large-v3",
  "code-gen": "bigcode/starcoder2-15b",
  "summarise": "nvidia/nemotron-3.5-lightning-30b-a3b",
  "super-vl": "nvidia/nemotron-3-ultra-550b-a55b"
}
```

### Tag-to-Model Mappings

| Tag | Model | Use Case |
|-----|-------|----------|
| `text-chat` | `nvidia/nemotron-3.5-lightning-30b-a3b` | General text conversations, questions, explanations |
| `image-ocr` | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | Optical character recognition from images |
| `image-caption` | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | Generate image captions |
| `audio-stt` | `openai/whisper-large-v3` | Speech-to-text transcription |
| `code-gen` | `bigcode/starcoder2-15b` | Code generation and programming tasks |
| `summarise` | `nvidia/nemotron-3.5-lightning-30b-a3b` | Text summarization |
| `super-vl` | `nvidia/nemotron-3-ultra-550b-a55b` | Ultra-large vision-language modeling; detailed visual question answering, multi-image reasoning, chart/graph interpretation, multilingual visual grounding |

### Model Comparison

| Aspect | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | `nvidia/nemotron-3-ultra-550b-a55b` |
|--------|-----------------------------------------------|-------------------------------------|
| **Scale** | ~30B parameters, distilled | 550B ultra-large |
| **Primary Use** | OCR, image caption, basic visual QA | Detailed visual QA, multi-image reasoning, chart/graph interpretation, multilingual visual grounding |
| **Performance** | Faster, lower latency, lighter resource use | Heavier, higher latency, more VRAM required |
| **Invocation** | `#nano-omni` or `#image-ocr` / `#image-caption` | `#super-vl` |

### Default Model

If no tag is recognized, the router falls back to:
```
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")
```

This can be overridden via environment variable.

## model_router.py

The core router implementation that:

### 1. Tag Extraction
```python
def extract_tag(user_msg: str) -> str | None:
    m = re.search(r"(?:--|#)([\w-]+)", user_msg, flags=re.I)
    if m:
        return m.group(1).lower()
    return None
```
- Looks for tags prefixed with `--` or `#`
- Example: `--text-chat Explain 6G` or `#image-ocr describe this`
- Returns the tag name without the prefix, lowercased

### 2. Payload Building
```python
def build_payload(tag: str, user_msg: str, media_path: str | None = None) -> tuple[dict, str]:
    model_name = MODEL_MAP.get(tag, DEFAULT_MODEL)
    
    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": user_msg}],
        "temperature": 0.2,
        "max_tokens": 512,
    }
    
    # Add media for vision tags
    if media_path and tag in ("image-ocr", "image-caption"):
        payload["images"] = [media_path]
    
    return payload, model_name
```
- Maps tag to model name from model_map.json
- Builds OpenAI-compatible chat completion payload
- Handles media attachment for vision tags

### 3. Model Calling
```python
def call_model(payload: dict) -> str:
    api_url = os.getenv("NIM_API_URL", "https://integrate.api.nvidia.com/v1/chat/completions")
    headers = {
        "Authorization": f"Bearer {os.getenv('NIM_API_KEY', '')}",
        "Content-Type": "application/json",
    }
    resp = requests.post(api_url, headers=headers, json=payload, timeout=30)
    return data["choices"][0]["message"]["content"]
```
- POSTs to NVIDIA NIM chat completions API
- Uses API key from environment
- Returns assistant message content

### 4. Main Entry Point
```python
def run(user_msg: str, media_path: str | None = None) -> str:
    tag = extract_tag(user_msg)
    
    if tag and tag in MODEL_MAP:
        payload, model_name = build_payload(tag, user_msg, media_path)
        result = call_model(payload)
        return f"(model {model_name}) {result}"
    else:
        # Fallback to DEFAULT_MODEL
        fallback_payload = {
            "model": DEFAULT_MODEL,
            "messages": [{"role": "user", "content": user_msg}],
            "temperature": 0.2,
            "max_tokens": 512,
        }
        return call_model(fallback_payload)
```
- If tag is recognized and in model_map: route to mapped model
- Otherwise: use DEFAULT_MODEL
- Prepends model name to result for debugging

### 5. Direct Execution
When run from command line:
```bash
python model_router.py "--text-chat Explain 6G technology"
```
- Extracts tag from arguments
- Routes to appropriate model
- Prints result to stdout

## Usage

### From Hermes CLI

```bash
# Text chat (default)
hermes ask "Explain 6G technology"

# With explicit tag
hermes ask --text-chat "Explain 6G technology"

# Image OCR (with attached image)
hermes ask --image-ocr https://example.com/image.png "Read the text in this image"

# Code generation
hermes ask --code-gen "write a python function that sorts a list"

# Speech transcription tag (with audio file)
hermes ask --audio-stt audio.wav "Transcribe this audio"
```

### Tag Syntax

- `--tag-name`: Standard tag format
- `#tag-name`: Alternative hash format
- Tag must be followed by the message text
- Media path/URL can be included after the tag if it's a vision/audio tag

### Example Interactions

```
User: hermes ask --code-gen "create a REST API in Python"
Router: (model bigcode/starcoder2-15b) Here's a Python REST API using Flask...

User: hermes ask --image-ocr https://example.com/form.png "What does this form say?"
Router: (model nvidia/nemotron-3-nano-omni-30b-a3b-reasoning) The form contains...

User: hermes ask "Just a general question"
Router: (model nvidia/nemotron-3.5-lightning-30b-a3b) 6G is the next generation...
```

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DEFAULT_MODEL` | `nvidia/nemotron-3.5-lightning-30b-a3b` | Fallback model when no tag matches |
| `NIM_API_URL` | `https://integrate.api.nvidia.com/v1/chat/completions` | NIM API endpoint URL |
| `NIM_API_KEY` | (required) | NVIDIA API key for authentication |

### Customizing Model Mappings

To add new tag-to-model mappings:

1. Edit `model_map.json` adding new entries:
```json
{
  "your-new-tag": "your-model-endpoint",
  ...
}
```

2. The router will automatically use the new mapping when `--your-new-tag` is detected in user messages.

## Debugging

The router prepends the model name to results:
```
(model nvidia/nemotron-3.5-lightning-30b-a3b) This is the assistant response
```

This helps identify which model was actually used, especially useful when falling back to DEFAULT_MODEL.

## Security & Credentials

- `NIM_API_KEY` should be kept secure and not committed to version control
- The router only uses the NIM chat completions API
- No credentials are stored in the model_map.json file
- API calls go directly to NVIDIA's infrastructure