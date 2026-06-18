---
name: music-generation
description: Generate music using MiniMax API with lyrics and style prompts
version: 1.0.0
source: minimax-platform-docs
---

# Music Generation Skill

Generate music using MiniMax's Music 2.6 API. Supports full songs with lyrics, instrumental tracks, and custom styles.

## Quick Start

### 1. Set API Key

```bash
export MINIMAX_API_KEY="your_api_key_here"
```

### 2. Generate Lyrics (Optional)

If you need lyrics, use the lyrics generation endpoint:

```python
import requests
import os

url = "https://api.minimaxi.com/v1/lyrics_generation"
api_key = os.environ.get("MINIMAX_API_KEY")

payload = {
    "mode": "write_full_song",
    "prompt": "一首欢乐的新年歌曲"
}
headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {api_key}"
}

response = requests.post(url, json=payload, headers=headers)
print(response.text)
```

### 3. Generate Music

```python
import requests
import json
import os

url = "https://api.minimaxi.com/v1/music_generation"
api_key = os.environ.get("MINIMAX_API_KEY")

headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {api_key}"
}

payload = {
    "model": "music-2.6",
    "prompt": "Mandopop, Festive, Upbeat, Celebration, New Year",
    "lyrics": "[Intro]\n嘿！新年到！\n(新年快乐！)\n...",
    "audio_setting": {
        "sample_rate": 44100,
        "bitrate": 256000,
        "format": "mp3"
    },
    "output_format": "url"
}

response = requests.post(url, headers=headers, json=payload)
result = response.json()
print(json.dumps(result, ensure_ascii=False, indent=2))
```

## Key Parameters

| Parameter | Description |
|-----------|-------------|
| `model` | Model version (e.g., `music-2.6`) |
| `prompt` | Music style, mood, and scene description |
| `lyrics` | Song lyrics with verse/chorus structure |
| `lyrics_optimizer` | Set to `true` to optimize lyrics auto-generation |
| `is_instrumental` | Set to `true` for instrumental-only music |
| `audio_setting` | Sample rate, bitrate, format config |
| `output_format` | Output format, use `url` for URL return |

## Style Examples

### Chinese Pop (Mandopop)
```
Mandopop, Romantic, Smooth, Love Song, Emotional
```

### Jazz
```
Jazz, Smooth, Relaxed, Lounge, Saxophone, Piano
```

### Chinese Traditional + Jazz Fusion
```
Chinese Traditional Instruments, Jazz, Fusion, Chillout, Guzheng, Saxophone, Relaxing
```

### Epic Orchestral
```
Epic, Orchestral, Cinematic, Dramatic, Strings, Percussion
```

### Electronic Dance
```
EDM, Electronic, Upbeat, Dance, Synth, Bass, Energetic
```

## Lyrics Format

Use section markers for structure:
- `[Intro]` - Introduction
- `[Verse]` - Verses
- `[Pre-Chorus]` - Build-up
- `[Chorus]` - Main chorus (hook)
- `[Bridge]` - Bridge section
- `[Outro]` - Ending
- `(spoken)` - Spoken parts or backing vocals

## Instrumental Generation

To generate pure instrumental music:

```python
payload = {
    "model": "music-2.6",
    "prompt": "Chinese Traditional Instruments, Jazz, Fusion, Relaxing, Guzheng, Saxophone",
    "is_instrumental": True,
    "audio_setting": {
        "sample_rate": 44100,
        "bitrate": 256000,
        "format": "mp3"
    },
    "output_format": "url"
}
```

## Workflow

1. **Define concept** - Describe the music style and mood
2. **Write/Generate lyrics** - Create or auto-generate lyrics
3. **Call music generation API** - Submit with prompt and lyrics
4. **Get URL** - Receive generated music URL
5. **Play/Use** - Use the audio in your application

## Related APIs

- [Lyrics Generation API](https://platform.minimaxi.com/docs/api-reference/lyrics-generation)
- [Music Generation API](https://platform.minimaxi.com/docs/api-reference/music-generation)
- [Pricing](https://platform.minimaxi.com/docs/guides/pricing-paygo#音乐)
- [Rate Limits](https://platform.minimaxi.com/docs/guides/rate-limits)
