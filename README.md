# Eos Silver 1st Gen

A lightweight, offline-first voice assistant for Raspberry Pi 3/4.

## Features

- **Wake Word Detection**: Say "Eos" or "Hey Eos" to activate
- **Offline Speech-to-Text**: Uses Vosk for local speech recognition
- **Offline Text-to-Speech**: Uses pyttsx3 for local voice synthesis
- **100+ Built-in Commands**: Time, jokes, facts, coin flips, trivia, and more
- **Web Search Fallback**: Searches Google for unknown questions
- **Low Resource Usage**: Designed for Raspberry Pi 3/4 constraints
- **Console Fallback**: Works without audio hardware for testing

## Requirements

- Raspberry Pi 3 or 4 (or any Linux system)
- Python 3.7+
- USB microphone/headset (recommended: USB gaming headset)
- Speaker or headset for audio output

## Installation

### 1. Install System Dependencies

```bash
sudo apt update
sudo apt install -y python3-pip python3-pyaudio portaudio19-dev espeak
```

### 2. Install Python Dependencies

```bash
pip3 install -r requirements.txt
```

### 3. Download Vosk Model

Download a small English model (~40MB) for offline speech recognition:

```bash
wget https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip
unzip vosk-model-small-en-us-0.15.zip
mv vosk-model-small-en-us-0.15 model
```

For better accuracy (larger model, ~1GB):
```bash
wget https://alphacephei.com/vosk/models/vosk-model-en-us-0.22.zip
unzip vosk-model-en-us-0.22.zip
mv vosk-model-en-us-0.22 model
```

## Usage

### Run the Assistant

```bash
python3 eos_assistant.py
```

### Voice Mode

If audio hardware is detected:
1. Say **"Eos"** or **"Hey Eos"** to wake the assistant
2. Speak your command or question
3. Eos will respond via TTS

### Console Mode

If no audio hardware is available (or for testing):
1. Press Enter or type "eos" to simulate wake
2. Type your command
3. View the response

### Example Commands

**Greetings:**
- "Hello"
- "How are you?"
- "Good morning"

**Time & Date:**
- "What time is it?"
- "What's the date?"
- "What day is it?"

**Fun:**
- "Tell me a joke"
- "Tell me a fact"
- "Flip a coin"
- "Roll a dice"
- "Pick a random number"

**Trivia:**
- "What is the capital of France?"
- "Who painted the Mona Lisa?"
- "What is the speed of light?"

**Search (falls back to web):**
- "What is quantum computing?"
- "Who is Albert Einstein?"
- "How do airplanes fly?"

**Control:**
- "Help" - List capabilities
- "Stop" / "Quit" / "Exit" - Shutdown

## Configuration

Edit the constants at the top of `eos_assistant.py`:

```python
SAMPLE_RATE = 16000          # Audio sample rate
CHUNK_SIZE = 1280            # Audio chunk size (~80ms)
LISTEN_TIMEOUT = 5.0         # Seconds to wait for command
SILENCE_THRESHOLD = 500      # RMS threshold for silence
SILENCE_DURATION = 1.5       # Seconds of silence to end listening
WAKE_THRESHOLD = 0.5         # Wake word confidence threshold
```

## Adding Custom Commands

### Quick Method: Edit commands.json

Add new patterns to `commands.json`:

```json
{
  "custom": {
    "turn on the lights": ["Turning on the lights!", "Lights on!"],
    "play relaxing music": ["Playing relaxing music now."]
  }
}
```

### Special Response Tokens

Use these tokens for dynamic responses:
- `TIME_RESPONSE` - Current time
- `DATE_RESPONSE` - Current date
- `WEEKDAY_RESPONSE` - Day of week
- `JOKE_RESPONSE` - Random joke
- `FACT_RESPONSE` - Random fact
- `COIN_FLIP` - Heads or tails
- `DICE_ROLL` - Roll 1-6
- `RANDOM_NUMBER` - Random 1-100
- `SEARCH_QUERY` - Web search

## Project Structure

```
.
├── eos_assistant.py   # Main assistant code
├── commands.json      # Command patterns and responses
├── requirements.txt   # Python dependencies
├── model/            # Vosk model directory (download separately)
└── README.md         # This file
```

## Troubleshooting

### No audio input detected
- Check USB headset is connected
- Run `arecord -l` to list recording devices
- Try `pulseaudio --start` if using PulseAudio

### PyAudio installation fails
```bash
sudo apt install portaudio19-dev python3-pyaudio
```

### Vosk model not found
- Ensure the model is extracted to a folder named `model`
- Check the path: `./model/` should contain files like `am/final.mdl`

### OpenWakeWord not loading
- OpenWakeWord requires ONNX runtime
- Install with: `pip3 install onnxruntime`

### High CPU usage
- Use a smaller Vosk model
- Increase `CHUNK_SIZE` for less frequent processing
- Reduce `SAMPLE_RATE` to 8000 (lower quality)

## Running as a Service

Create a systemd service for auto-start:

```bash
sudo nano /etc/systemd/system/eos.service
```

```ini
[Unit]
Description=Eos Voice Assistant
After=sound.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/eos
ExecStart=/usr/bin/python3 /home/pi/eos/eos_assistant.py
Restart=always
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

Open source - feel free to modify and distribute.

## Contributing

1. Fork the repository
2. Add commands to `commands.json`
3. Submit a pull request

---

*Eos Silver 1st Gen - Your lightweight voice companion for Raspberry Pi*
