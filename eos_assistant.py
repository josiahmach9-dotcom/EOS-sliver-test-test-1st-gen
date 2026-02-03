#!/usr/bin/env python3
"""
Eos Silver 1st Gen - Lightweight Offline Voice Assistant
For Raspberry Pi 3/4 with USB headset

Wake word: "Eos" or "hey Eos"
"""

import json
import random
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import numpy as np
import pyaudio
import pyttsx3
import requests
from bs4 import BeautifulSoup
from openwakeword.model import Model as WakeWordModel
from vosk import Model as VoskModel, KaldiRecognizer

# Audio configuration
SAMPLE_RATE = 16000
CHUNK_SIZE = 1280  # ~80ms at 16kHz, good for wake word detection
CHANNELS = 1
FORMAT = pyaudio.paInt16

# Paths
SCRIPT_DIR = Path(__file__).parent
COMMANDS_FILE = SCRIPT_DIR / "commands.json"
VOSK_MODEL_PATH = SCRIPT_DIR / "vosk-model-small-en-us-0.15"

# Timeouts
LISTEN_TIMEOUT = 5.0  # seconds to listen for command after wake word
SILENCE_THRESHOLD = 500  # amplitude threshold for silence detection
SILENCE_DURATION = 1.5  # seconds of silence to end listening

# Global state
audio: Optional[pyaudio.PyAudio] = None
tts_engine: Optional[pyttsx3.Engine] = None
wake_model: Optional[WakeWordModel] = None
vosk_model: Optional[VoskModel] = None
commands_db: dict = {}


def load_commands() -> dict:
    """Load command/response database from JSON file."""
    if not COMMANDS_FILE.exists():
        print(f"Warning: {COMMANDS_FILE} not found, using empty database")
        return {}
    
    with open(COMMANDS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    return data.get("commands", {})


def init_audio() -> pyaudio.PyAudio:
    """Initialize PyAudio instance."""
    return pyaudio.PyAudio()


def init_tts() -> pyttsx3.Engine:
    """Initialize text-to-speech engine with optimized settings."""
    engine = pyttsx3.init()
    engine.setProperty("rate", 150)  # speaking rate
    engine.setProperty("volume", 0.9)
    return engine


def init_wake_word() -> WakeWordModel:
    """Initialize wake word detection model."""
    # openwakeword comes with built-in models including "hey_jarvis" 
    # We'll use a custom model path if available, otherwise use built-in
    return WakeWordModel(
        wakeword_models=["hey_jarvis"],  # closest built-in to "hey eos"
        inference_framework="onnx"
    )


def init_vosk() -> Optional[VoskModel]:
    """Initialize Vosk speech recognition model."""
    if not VOSK_MODEL_PATH.exists():
        print(f"Warning: Vosk model not found at {VOSK_MODEL_PATH}")
        print("Download from: https://alphacephei.com/vosk/models")
        print("Recommended: vosk-model-small-en-us-0.15")
        return None
    
    return VoskModel(str(VOSK_MODEL_PATH))


def speak(text: str) -> None:
    """Speak text using TTS engine."""
    if not tts_engine:
        print(f"[TTS] {text}")
        return
    
    try:
        tts_engine.say(text)
        tts_engine.runAndWait()
    except Exception as e:
        print(f"TTS error: {e}")


def get_audio_stream(audio_instance: pyaudio.PyAudio) -> Optional[pyaudio.Stream]:
    """Open audio input stream with error handling."""
    try:
        stream = audio_instance.open(
            format=FORMAT,
            channels=CHANNELS,
            rate=SAMPLE_RATE,
            input=True,
            frames_per_buffer=CHUNK_SIZE
        )
        return stream
    except Exception as e:
        print(f"Audio stream error: {e}")
        return None


def calculate_amplitude(audio_data: bytes) -> float:
    """Calculate RMS amplitude of audio chunk."""
    samples = np.frombuffer(audio_data, dtype=np.int16)
    return np.sqrt(np.mean(samples.astype(np.float32) ** 2))


def listen_for_wake_word(stream: pyaudio.Stream) -> bool:
    """Listen for wake word detection. Returns True when wake word detected."""
    if not wake_model:
        return False
    
    try:
        audio_data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
        audio_array = np.frombuffer(audio_data, dtype=np.int16)
        
        # openwakeword expects float32 normalized audio
        audio_float = audio_array.astype(np.float32) / 32768.0
        
        prediction = wake_model.predict(audio_float)
        
        # Check if any wake word detected (threshold > 0.5)
        for model_name, score in prediction.items():
            if score > 0.5:
                print(f"Wake word detected: {model_name} ({score:.2f})")
                return True
        
        return False
    except Exception as e:
        print(f"Wake word detection error: {e}")
        return False


def listen_for_command(stream: pyaudio.Stream) -> str:
    """Listen for voice command after wake word. Returns transcribed text."""
    if not vosk_model:
        return ""
    
    recognizer = KaldiRecognizer(vosk_model, SAMPLE_RATE)
    recognizer.SetWords(True)
    
    frames = []
    silence_start = None
    start_time = time.time()
    
    print("Listening for command...")
    
    while True:
        # Check timeout
        if time.time() - start_time > LISTEN_TIMEOUT:
            print("Listen timeout")
            break
        
        try:
            audio_data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
            frames.append(audio_data)
            
            amplitude = calculate_amplitude(audio_data)
            
            # Track silence for end-of-speech detection
            if amplitude < SILENCE_THRESHOLD:
                if silence_start is None:
                    silence_start = time.time()
                elif time.time() - silence_start > SILENCE_DURATION:
                    print("End of speech detected")
                    break
            else:
                silence_start = None
            
            # Feed to recognizer
            if recognizer.AcceptWaveform(audio_data):
                result = json.loads(recognizer.Result())
                text = result.get("text", "").strip()
                if text:
                    return text
        
        except Exception as e:
            print(f"Listening error: {e}")
            break
    
    # Get final result
    result = json.loads(recognizer.FinalResult())
    return result.get("text", "").strip()


def find_command_response(text: str) -> Optional[str]:
    """Find matching command and return response. Returns None if not found."""
    text_lower = text.lower().strip()
    
    if not text_lower:
        return None
    
    # Search through all command categories
    for category, commands in commands_db.items():
        for trigger, responses in commands.items():
            # Check if trigger is in the spoken text
            if trigger in text_lower or text_lower in trigger:
                response = random.choice(responses) if isinstance(responses, list) else responses
                return handle_special_response(response)
    
    return None


def handle_special_response(response: str) -> str:
    """Handle special response codes that require dynamic content."""
    if response == "time":
        now = datetime.now()
        return f"It's {now.strftime('%I:%M %p')}"
    
    if response == "date":
        now = datetime.now()
        return f"Today is {now.strftime('%A, %B %d, %Y')}"
    
    if response == "coin_flip":
        result = random.choice(["heads", "tails"])
        return f"I flipped a coin and got {result}!"
    
    if response == "dice_roll":
        result = random.randint(1, 6)
        return f"I rolled a {result}!"
    
    if response == "random_number":
        result = random.randint(1, 100)
        return f"Here's a random number: {result}"
    
    if response == "search":
        return None  # Signal to perform web search
    
    return response


def search_google(query: str) -> str:
    """Perform Google search and return crude summary (first snippets)."""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36"
        }
        url = f"https://www.google.com/search?q={requests.utils.quote(query)}"
        
        response = requests.get(url, headers=headers, timeout=5)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Try to find search result snippets
        snippets = []
        
        # Look for common snippet containers
        for selector in ["div.BNeawe", "span.st", "div.VwiC3b"]:
            for elem in soup.select(selector)[:3]:
                text = elem.get_text(strip=True)
                if text and len(text) > 20:
                    snippets.append(text)
        
        if snippets:
            combined = " ".join(snippets)[:250]
            # Clean up the text
            combined = combined.replace("\n", " ").strip()
            if combined:
                return f"I found this: {combined}"
        
        return "Sorry, I couldn't find a good answer for that."
    
    except requests.RequestException as e:
        print(f"Search error: {e}")
        return "Sorry, I couldn't search the web right now."


def process_command(text: str) -> str:
    """Process spoken command and return response."""
    if not text:
        return "I didn't catch that. Could you repeat?"
    
    print(f"Processing: '{text}'")
    
    # Check for exit commands
    exit_words = ["exit", "quit", "shutdown", "goodbye", "bye"]
    if any(word in text.lower() for word in exit_words):
        response = find_command_response(text)
        if response:
            speak(response)
        return "EXIT"
    
    # Try to find a matching command
    response = find_command_response(text)
    
    if response:
        return response
    
    # Fall back to web search
    print(f"No command match, searching for: {text}")
    return search_google(text)


def play_acknowledgment() -> None:
    """Play a short sound or speak to acknowledge wake word."""
    speak("Yes?")


def run_assistant() -> None:
    """Main assistant loop."""
    global audio, tts_engine, wake_model, vosk_model, commands_db
    
    print("=" * 50)
    print("Eos Silver 1st Gen - Voice Assistant")
    print("=" * 50)
    
    # Initialize components
    print("Loading commands database...")
    commands_db = load_commands()
    print(f"Loaded {sum(len(c) for c in commands_db.values())} commands")
    
    print("Initializing audio...")
    audio = init_audio()
    
    print("Initializing TTS...")
    tts_engine = init_tts()
    
    print("Initializing wake word detection...")
    try:
        wake_model = init_wake_word()
    except Exception as e:
        print(f"Wake word init failed: {e}")
        print("Running without wake word detection - will listen continuously")
        wake_model = None
    
    print("Initializing speech recognition...")
    vosk_model = init_vosk()
    
    if not vosk_model:
        print("ERROR: Vosk model required but not found!")
        print("Please download and extract vosk-model-small-en-us-0.15")
        return
    
    # Open audio stream
    stream = get_audio_stream(audio)
    if not stream:
        print("ERROR: Could not open audio stream!")
        return
    
    print("\n" + "=" * 50)
    print("Ready! Say 'Hey Jarvis' (or speak directly if no wake word)")
    print("Commands: 'exit', 'quit', or 'shutdown' to stop")
    print("=" * 50 + "\n")
    
    speak("Eos is ready. How can I help you?")
    
    running = True
    
    while running:
        try:
            # If wake word model is available, wait for wake word
            if wake_model:
                if not listen_for_wake_word(stream):
                    continue
                
                # Wake word detected
                play_acknowledgment()
            
            # Listen for command
            text = listen_for_command(stream)
            
            if not text:
                speak("I didn't hear anything. Try again.")
                continue
            
            # Process command
            response = process_command(text)
            
            if response == "EXIT":
                running = False
                continue
            
            # Speak response
            speak(response)
            
            # Small pause before listening again
            time.sleep(0.5)
        
        except KeyboardInterrupt:
            print("\nInterrupted by user")
            running = False
        
        except Exception as e:
            print(f"Error in main loop: {e}")
            time.sleep(1)  # Prevent rapid error loops
    
    # Cleanup
    print("Shutting down...")
    
    if stream:
        stream.stop_stream()
        stream.close()
    
    if audio:
        audio.terminate()
    
    print("Goodbye!")


def run_without_wake_word() -> None:
    """Alternative mode: listen continuously without wake word detection."""
    global audio, tts_engine, vosk_model, commands_db
    
    print("=" * 50)
    print("Eos Silver 1st Gen - Continuous Listen Mode")
    print("=" * 50)
    
    print("Loading commands database...")
    commands_db = load_commands()
    
    print("Initializing audio...")
    audio = init_audio()
    
    print("Initializing TTS...")
    tts_engine = init_tts()
    
    print("Initializing speech recognition...")
    vosk_model = init_vosk()
    
    if not vosk_model:
        print("ERROR: Vosk model required!")
        return
    
    stream = get_audio_stream(audio)
    if not stream:
        print("ERROR: Could not open audio stream!")
        return
    
    print("\nReady! Speak your command (Ctrl+C to exit)\n")
    speak("Eos is ready in continuous mode.")
    
    running = True
    
    while running:
        try:
            print("\nListening...")
            text = listen_for_command(stream)
            
            if not text:
                continue
            
            response = process_command(text)
            
            if response == "EXIT":
                running = False
                continue
            
            speak(response)
            time.sleep(0.3)
        
        except KeyboardInterrupt:
            running = False
        
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(1)
    
    if stream:
        stream.stop_stream()
        stream.close()
    
    if audio:
        audio.terminate()
    
    print("Goodbye!")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--no-wake":
        run_without_wake_word()
    else:
        run_assistant()
