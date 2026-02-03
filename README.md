# Eos Silver 1st Gen

A lightweight, offline-first voice assistant for Raspberry Pi 3/4.

## Features

- **Wake Word Detection**: Responds to voice activation (using openwakeword)
- **Offline Speech Recognition**: Uses Vosk for local STT processing
- **Offline Text-to-Speech**: Uses pyttsx3 for local TTS
- **100+ Built-in Commands**: Greetings, time/date, jokes, facts, utilities
- **Web Search Fallback**: Google search scrape for unknown queries
- **Low Resource Usage**: Optimized for Raspberry Pi hardware

## Requirements

- Raspberry Pi 3 or 4 (Debian/Raspberry Pi OS)
- USB headset with microphone (or USB mic + speakers)
- Python 3.8+
- ~200MB disk space for Vosk model

## Quick Start

### 1. Install System Dependencies

```bash
sudo apt update
sudo apt install -y python3-pip python3-venv portaudio19-dev espeak
```

### 2. Create Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Python Dependencies

```bash
pip install -r requirements.txt
```

### 4. Download Vosk Model

```bash
# Download the small English model (~40MB)
wget https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip
unzip vosk-model-small-en-us-0.15.zip
rm vosk-model-small-en-us-0.15.zip
```

### 5. Run the Assistant

```bash
# With wake word detection
python eos_assistant.py

# Without wake word (continuous listening mode)
python eos_assistant.py --no-wake
```

## Usage

### Wake Word Mode (Default)

1. Say "Hey Jarvis" to activate (closest built-in wake word)
2. Wait for "Yes?" acknowledgment
3. Speak your command
4. Listen to the response

### Continuous Mode

Run with `--no-wake` flag to skip wake word detection. The assistant will listen continuously.

### Example Commands

| Category | Examples |
|----------|----------|
| **Greetings** | "hello", "how are you", "thank you" |
| **Time/Date** | "what time is it", "what's the date" |
| **Fun** | "tell me a joke", "fun fact", "motivate me" |
| **Knowledge** | "what is python", "what is pi", "who was einstein" |
| **Utilities** | "flip a coin", "roll a dice", "random number" |
| **System** | "help", "status", "exit" |

### Expanding Commands

Edit `commands.json` to add more commands:

```json
{
  "commands": {
    "your_category": {
      "trigger phrase": ["response 1", "response 2"],
      "another trigger": ["single response"]
    }
  }
}
```

Special response codes:
- `"time"` - Returns current time
- `"date"` - Returns current date
- `"coin_flip"` - Flips a coin
- `"dice_roll"` - Rolls a 6-sided die
- `"random_number"` - Generates 1-100
- `"search"` - Triggers web search

## Configuration

Edit constants in `eos_assistant.py`:

```python
SAMPLE_RATE = 16000        # Audio sample rate
CHUNK_SIZE = 1280          # Audio chunk size
LISTEN_TIMEOUT = 5.0       # Seconds to wait for command
SILENCE_THRESHOLD = 500    # Amplitude for silence detection
SILENCE_DURATION = 1.5     # Seconds of silence to stop listening
```

## Troubleshooting

### No audio input

```bash
# List audio devices
arecord -l

# Test microphone
arecord -d 5 test.wav && aplay test.wav
```

### PyAudio errors

```bash
sudo apt install portaudio19-dev
pip install --upgrade pyaudio
```

### TTS not working

```bash
sudo apt install espeak espeak-ng
```

### Permission denied on audio

```bash
sudo usermod -a -G audio $USER
# Logout and login again
```

## Architecture

```
eos_assistant.py     # Main application
commands.json        # Command/response database
requirements.txt     # Python dependencies
vosk-model-*/        # Vosk STT model (download separately)
```

## Running as Service (Optional)

Create `/etc/systemd/system/eos.service`:

```ini
[Unit]
Description=Eos Voice Assistant
After=sound.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/eos
ExecStart=/home/pi/eos/venv/bin/python /home/pi/eos/eos_assistant.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl enable eos
sudo systemctl start eos
```

## License

MIT License
