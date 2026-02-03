#!/usr/bin/env python3
"""
Eos Silver 1st Gen - Lightweight Offline Voice Assistant for Raspberry Pi 3/4

Wake on "Eos" or "hey Eos" -> listen for command -> respond via TTS.
Runs forever in a loop, low CPU/memory footprint.
"""

import json
import random
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pyttsx3
import requests
from bs4 import BeautifulSoup

# Conditional imports with fallback messages
try:
    import pyaudio
    PYAUDIO_AVAILABLE = True
except ImportError:
    PYAUDIO_AVAILABLE = False
    print("[WARN] pyaudio not installed - audio features disabled")

try:
    from vosk import Model, KaldiRecognizer
    VOSK_AVAILABLE = True
except ImportError:
    VOSK_AVAILABLE = False
    print("[WARN] vosk not installed - STT features disabled")

try:
    from openwakeword.model import Model as WakeWordModel
    OPENWAKEWORD_AVAILABLE = True
except ImportError:
    OPENWAKEWORD_AVAILABLE = False
    print("[WARN] openwakeword not installed - wake word detection disabled")


# ============================================================================
# CONFIGURATION
# ============================================================================

SAMPLE_RATE = 16000
CHUNK_SIZE = 1280  # ~80ms at 16kHz, good balance for Pi
CHANNELS = 1
FORMAT_PAUDIO = None  # Set after pyaudio init
LISTEN_TIMEOUT = 5.0  # seconds to wait for command after wake
SILENCE_THRESHOLD = 500  # RMS threshold for silence detection
SILENCE_DURATION = 1.5  # seconds of silence to end listening

VOSK_MODEL_PATH = "model"  # Path to vosk model folder
WAKE_WORDS = ["eos", "hey eos", "hey_eos", "alexa"]  # openwakeword model names to try
WAKE_THRESHOLD = 0.5  # confidence threshold for wake word

COMMANDS_FILE = Path(__file__).parent / "commands.json"

# Global state (initialized in setup)
_audio = None
_tts_engine = None
_vosk_model = None
_vosk_recognizer = None
_wake_model = None
_commands = {}

# Jokes and facts for dynamic responses
JOKES = [
    "Why do programmers prefer dark mode? Because light attracts bugs!",
    "Why was the computer cold? It left its Windows open!",
    "What do you call a computer that sings? A-Dell!",
    "Why did the developer go broke? Because he used up all his cache!",
    "Why do Java developers wear glasses? Because they don't C#!",
    "What's a computer's favorite snack? Microchips!",
    "Why was the JavaScript developer sad? Because he didn't Node how to Express himself!",
    "What do you call 8 hobbits? A hobbyte!",
    "Why did the computer go to the doctor? Because it had a virus!",
    "What's a robot's favorite type of music? Heavy metal!",
    "Why did the computer keep freezing? It left too many windows open!",
    "How does a computer get drunk? It takes screenshots!",
    "Why are computers so smart? They listen to their motherboard!",
    "What do you call a sleeping dinosaur? A dino-snore!",
    "Why don't scientists trust atoms? Because they make up everything!",
]

FACTS = [
    "Honey never spoils. Archaeologists have found 3000-year-old honey in Egyptian tombs that was still edible.",
    "Octopuses have three hearts and blue blood.",
    "A group of flamingos is called a 'flamboyance'.",
    "Bananas are berries, but strawberries aren't.",
    "The shortest war in history lasted 38 to 45 minutes, between Britain and Zanzibar.",
    "Cows have best friends and get stressed when separated.",
    "A day on Venus is longer than a year on Venus.",
    "The inventor of the Pringles can is buried in one.",
    "Wombat poop is cube-shaped.",
    "There are more possible iterations of a game of chess than atoms in the observable universe.",
    "Scotland's national animal is the unicorn.",
    "The dot over the letters 'i' and 'j' is called a tittle.",
    "A jiffy is an actual unit of time: one trillionth of a second.",
    "Dolphins have names for each other.",
    "The Eiffel Tower can grow up to 6 inches taller during summer due to heat expansion.",
]


# ============================================================================
# SETUP FUNCTIONS
# ============================================================================

def load_commands() -> dict:
    """Load commands from JSON file."""
    if not COMMANDS_FILE.exists():
        print(f"[WARN] Commands file not found: {COMMANDS_FILE}")
        return {}
    
    try:
        with open(COMMANDS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        print(f"[ERROR] Invalid JSON in commands file: {e}")
        return {}


def init_tts() -> pyttsx3.Engine:
    """Initialize text-to-speech engine."""
    engine = pyttsx3.init()
    engine.setProperty("rate", 150)  # Slightly slower for clarity
    engine.setProperty("volume", 0.9)
    
    # Try to use a natural voice if available
    voices = engine.getProperty("voices")
    for voice in voices:
        if "english" in voice.name.lower():
            engine.setProperty("voice", voice.id)
            break
    
    return engine


def init_audio():
    """Initialize PyAudio for microphone input."""
    if not PYAUDIO_AVAILABLE:
        return None
    
    global FORMAT_PAUDIO
    audio = pyaudio.PyAudio()
    FORMAT_PAUDIO = pyaudio.paInt16
    return audio


def init_vosk():
    """Initialize Vosk speech recognition model."""
    if not VOSK_AVAILABLE:
        return None, None
    
    model_path = Path(VOSK_MODEL_PATH)
    if not model_path.exists():
        print(f"[WARN] Vosk model not found at: {model_path}")
        print("[INFO] Download a model from https://alphacephei.com/vosk/models")
        print("[INFO] Recommended: vosk-model-small-en-us-0.15 (~40MB)")
        return None, None
    
    try:
        model = Model(str(model_path))
        recognizer = KaldiRecognizer(model, SAMPLE_RATE)
        return model, recognizer
    except Exception as e:
        print(f"[ERROR] Failed to load Vosk model: {e}")
        return None, None


def init_wake_word():
    """Initialize OpenWakeWord for wake word detection."""
    if not OPENWAKEWORD_AVAILABLE:
        return None
    
    try:
        # Try to load built-in models
        model = WakeWordModel(inference_framework="onnx")
        return model
    except Exception as e:
        print(f"[WARN] Failed to init wake word model: {e}")
        return None


def setup():
    """Initialize all components."""
    global _audio, _tts_engine, _vosk_model, _vosk_recognizer, _wake_model, _commands
    
    print("[INFO] Initializing Eos Silver 1st Gen...")
    
    _commands = load_commands()
    print(f"[INFO] Loaded {sum(len(v) for v in _commands.values())} command patterns")
    
    _tts_engine = init_tts()
    print("[INFO] TTS engine initialized")
    
    _audio = init_audio()
    if _audio:
        print("[INFO] Audio system initialized")
    
    _vosk_model, _vosk_recognizer = init_vosk()
    if _vosk_model:
        print("[INFO] Vosk STT model loaded")
    
    _wake_model = init_wake_word()
    if _wake_model:
        print("[INFO] Wake word detection ready")
    
    print("[INFO] Eos is ready!")


# ============================================================================
# AUDIO FUNCTIONS
# ============================================================================

def get_audio_stream():
    """Open audio input stream from default microphone."""
    if not _audio or not FORMAT_PAUDIO:
        return None
    
    try:
        stream = _audio.open(
            format=FORMAT_PAUDIO,
            channels=CHANNELS,
            rate=SAMPLE_RATE,
            input=True,
            frames_per_buffer=CHUNK_SIZE
        )
        return stream
    except Exception as e:
        print(f"[ERROR] Failed to open audio stream: {e}")
        return None


def read_audio_chunk(stream) -> np.ndarray | None:
    """Read a chunk of audio data from stream."""
    if not stream:
        return None
    
    try:
        data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
        return np.frombuffer(data, dtype=np.int16)
    except Exception as e:
        print(f"[WARN] Audio read error: {e}")
        return None


def calculate_rms(audio_chunk: np.ndarray) -> float:
    """Calculate RMS (volume level) of audio chunk."""
    if audio_chunk is None or len(audio_chunk) == 0:
        return 0.0
    return float(np.sqrt(np.mean(audio_chunk.astype(np.float32) ** 2)))


def is_silence(audio_chunk: np.ndarray) -> bool:
    """Check if audio chunk is silence."""
    return calculate_rms(audio_chunk) < SILENCE_THRESHOLD


def close_stream(stream):
    """Safely close audio stream."""
    if stream:
        try:
            stream.stop_stream()
            stream.close()
        except Exception:
            pass


# ============================================================================
# SPEECH FUNCTIONS
# ============================================================================

def speak(text: str):
    """Speak text using TTS engine."""
    if not _tts_engine or not text:
        print(f"[EOS] {text}")
        return
    
    print(f"[EOS] {text}")
    try:
        _tts_engine.say(text)
        _tts_engine.runAndWait()
    except Exception as e:
        print(f"[ERROR] TTS error: {e}")


def listen_for_wake_word() -> bool:
    """Listen for wake word. Returns True if detected."""
    if not _wake_model or not _audio:
        # Fallback: just return True to simulate wake
        return True
    
    stream = get_audio_stream()
    if not stream:
        return True  # Fallback
    
    try:
        while True:
            chunk = read_audio_chunk(stream)
            if chunk is None:
                continue
            
            # Convert to float32 for openwakeword
            audio_float = chunk.astype(np.float32) / 32768.0
            
            # Run wake word detection
            prediction = _wake_model.predict(audio_float)
            
            # Check all wake word models
            for name, scores in prediction.items():
                if any(s > WAKE_THRESHOLD for s in scores):
                    print(f"[INFO] Wake word detected: {name}")
                    return True
    except KeyboardInterrupt:
        return False
    finally:
        close_stream(stream)


def listen_for_command() -> str:
    """Listen for and transcribe user command."""
    if not _vosk_recognizer or not _audio:
        # Fallback: get input from console
        return input("[INPUT] Enter command: ").strip().lower()
    
    stream = get_audio_stream()
    if not stream:
        return ""
    
    speak("I'm listening.")
    
    _vosk_recognizer.Reset()
    silence_start = None
    start_time = time.time()
    
    try:
        while True:
            # Timeout check
            if time.time() - start_time > LISTEN_TIMEOUT:
                break
            
            chunk = read_audio_chunk(stream)
            if chunk is None:
                continue
            
            # Check for silence (to detect end of speech)
            if is_silence(chunk):
                if silence_start is None:
                    silence_start = time.time()
                elif time.time() - silence_start > SILENCE_DURATION:
                    break
            else:
                silence_start = None
            
            # Feed audio to recognizer
            data = chunk.tobytes()
            if _vosk_recognizer.AcceptWaveform(data):
                result = json.loads(_vosk_recognizer.Result())
                text = result.get("text", "")
                if text:
                    return text.lower()
        
        # Get final result
        result = json.loads(_vosk_recognizer.FinalResult())
        return result.get("text", "").lower()
    
    except KeyboardInterrupt:
        return ""
    finally:
        close_stream(stream)


# ============================================================================
# COMMAND PROCESSING
# ============================================================================

def get_time_response() -> str:
    """Get current time as spoken response."""
    now = datetime.now()
    return now.strftime("It's %I:%M %p.")


def get_date_response() -> str:
    """Get current date as spoken response."""
    now = datetime.now()
    return now.strftime("Today is %A, %B %d, %Y.")


def get_weekday_response() -> str:
    """Get current day of week."""
    return datetime.now().strftime("Today is %A.")


def get_month_response() -> str:
    """Get current month."""
    return datetime.now().strftime("It's %B.")


def get_year_response() -> str:
    """Get current year."""
    return datetime.now().strftime("The year is %Y.")


def get_joke() -> str:
    """Get a random joke."""
    return random.choice(JOKES)


def get_fact() -> str:
    """Get a random fun fact."""
    return random.choice(FACTS)


def flip_coin() -> str:
    """Flip a coin."""
    return random.choice(["It's heads!", "It's tails!"])


def roll_dice() -> str:
    """Roll a six-sided die."""
    result = random.randint(1, 6)
    return f"You rolled a {result}!"


def random_number() -> str:
    """Generate a random number between 1 and 100."""
    num = random.randint(1, 100)
    return f"Your random number is {num}."


def web_search(query: str) -> str:
    """Search Google and return a crude summary of snippets."""
    if not query:
        return "I need something to search for."
    
    try:
        url = "https://www.google.com/search"
        headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
        }
        params = {"q": query}
        
        response = requests.get(url, headers=headers, params=params, timeout=5)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Try to extract featured snippet or search result snippets
        snippets = []
        
        # Look for featured snippet
        featured = soup.find("div", {"data-md": True})
        if featured:
            text = featured.get_text(strip=True)
            if text:
                snippets.append(text)
        
        # Look for regular result snippets
        for div in soup.find_all("div", class_="BNeawe"):
            text = div.get_text(strip=True)
            if text and len(text) > 20:
                snippets.append(text)
                if len(snippets) >= 3:
                    break
        
        if not snippets:
            # Fallback: grab any reasonable text
            for span in soup.find_all("span"):
                text = span.get_text(strip=True)
                if len(text) > 30 and "google" not in text.lower():
                    snippets.append(text)
                    if len(snippets) >= 2:
                        break
        
        if snippets:
            combined = " ".join(snippets)
            # Truncate to ~250 chars
            if len(combined) > 250:
                combined = combined[:247] + "..."
            return f"Here's what I found: {combined}"
        
        return "I couldn't find any relevant information."
    
    except requests.RequestException as e:
        print(f"[WARN] Search error: {e}")
        return "Sorry, I couldn't search the web right now."
    except Exception as e:
        print(f"[ERROR] Search parsing error: {e}")
        return "I had trouble understanding the search results."


def extract_search_query(text: str) -> str:
    """Extract the search query from user input."""
    # Remove common prefixes
    prefixes = [
        "search for", "look up", "find information about", "google",
        "what is", "who is", "where is", "when was", "how do", "why is",
        "define", "explain", "search", "find"
    ]
    
    query = text.lower().strip()
    for prefix in prefixes:
        if query.startswith(prefix):
            query = query[len(prefix):].strip()
            break
    
    return query


def match_command(text: str) -> str | None:
    """Match user text to a command and return response."""
    if not text:
        return None
    
    text_lower = text.lower().strip()
    
    # Check all command categories
    for category, commands in _commands.items():
        for pattern, responses in commands.items():
            # Exact match or starts with
            if text_lower == pattern or text_lower.startswith(pattern + " "):
                response = random.choice(responses)
                
                # Handle special response tokens
                if response == "TIME_RESPONSE":
                    return get_time_response()
                elif response == "DATE_RESPONSE":
                    return get_date_response()
                elif response == "WEEKDAY_RESPONSE":
                    return get_weekday_response()
                elif response == "MONTH_RESPONSE":
                    return get_month_response()
                elif response == "YEAR_RESPONSE":
                    return get_year_response()
                elif response == "JOKE_RESPONSE":
                    return get_joke()
                elif response == "FACT_RESPONSE":
                    return get_fact()
                elif response == "COIN_FLIP":
                    return flip_coin()
                elif response == "DICE_ROLL":
                    return roll_dice()
                elif response == "RANDOM_NUMBER":
                    return random_number()
                elif response == "SEARCH_QUERY":
                    query = extract_search_query(text_lower)
                    return web_search(query)
                
                return response
    
    # Check for partial matches (command pattern contained in text)
    for category, commands in _commands.items():
        for pattern, responses in commands.items():
            if pattern in text_lower:
                response = random.choice(responses)
                
                # Handle special tokens (same as above)
                if response in ("TIME_RESPONSE", "DATE_RESPONSE", "WEEKDAY_RESPONSE",
                               "MONTH_RESPONSE", "YEAR_RESPONSE"):
                    if response == "TIME_RESPONSE":
                        return get_time_response()
                    elif response == "DATE_RESPONSE":
                        return get_date_response()
                    elif response == "WEEKDAY_RESPONSE":
                        return get_weekday_response()
                    elif response == "MONTH_RESPONSE":
                        return get_month_response()
                    elif response == "YEAR_RESPONSE":
                        return get_year_response()
                elif response == "JOKE_RESPONSE":
                    return get_joke()
                elif response == "FACT_RESPONSE":
                    return get_fact()
                elif response == "COIN_FLIP":
                    return flip_coin()
                elif response == "DICE_ROLL":
                    return roll_dice()
                elif response == "RANDOM_NUMBER":
                    return random_number()
                elif response == "SEARCH_QUERY":
                    query = extract_search_query(text_lower)
                    return web_search(query)
                
                return response
    
    return None


def should_exit(text: str) -> bool:
    """Check if user wants to exit."""
    exit_commands = ["stop", "quit", "exit", "goodbye", "bye", "shut down", "shutdown"]
    return any(cmd in text.lower() for cmd in exit_commands)


def process_command(text: str) -> str:
    """Process user command and return response."""
    if not text:
        return "I didn't catch that. Could you repeat?"
    
    # Try to match a known command
    response = match_command(text)
    if response:
        return response
    
    # Fallback: web search
    print(f"[INFO] No command match, searching: {text}")
    return web_search(text)


# ============================================================================
# MAIN LOOP
# ============================================================================

def run_console_mode():
    """Run in console mode (no audio hardware)."""
    print("\n[INFO] Running in console mode (type commands)")
    print("[INFO] Say 'eos' or just press Enter to start, then type your command")
    print("[INFO] Type 'exit' or 'quit' to stop\n")
    
    while True:
        try:
            # Simulate wake word
            wake_input = input("\n[WAKE] Press Enter or type 'eos': ").strip().lower()
            if wake_input and "eos" not in wake_input and wake_input not in ("", "hey"):
                continue
            
            # Get command
            command = input("[YOU] ").strip()
            if not command:
                speak("I didn't hear anything.")
                continue
            
            # Check for exit
            if should_exit(command):
                speak(random.choice(["Goodbye!", "See you later!", "Bye!"]))
                break
            
            # Process and respond
            response = process_command(command)
            speak(response)
            
        except KeyboardInterrupt:
            print("\n[INFO] Interrupted")
            speak("Goodbye!")
            break
        except EOFError:
            break


def run_voice_mode():
    """Run in full voice mode with wake word detection."""
    print("\n[INFO] Running in voice mode")
    print("[INFO] Say 'Eos' or 'Hey Eos' to wake me")
    print("[INFO] Press Ctrl+C to stop\n")
    
    while True:
        try:
            # Wait for wake word
            print("[LISTENING] Waiting for wake word...")
            if not listen_for_wake_word():
                break
            
            # Get command
            command = listen_for_command()
            if not command:
                speak("I didn't catch that.")
                continue
            
            print(f"[YOU] {command}")
            
            # Check for exit
            if should_exit(command):
                speak(random.choice(["Goodbye!", "See you later!", "Bye!"]))
                break
            
            # Process and respond
            response = process_command(command)
            speak(response)
            
            # Small delay before listening again
            time.sleep(0.5)
            
        except KeyboardInterrupt:
            print("\n[INFO] Interrupted")
            speak("Goodbye!")
            break


def main():
    """Main entry point."""
    setup()
    
    # Determine mode based on available hardware
    has_audio = _audio is not None
    has_stt = _vosk_model is not None
    has_wake = _wake_model is not None
    
    if has_audio and has_stt:
        run_voice_mode()
    else:
        print("\n[INFO] Audio/STT not fully available, falling back to console mode")
        run_console_mode()
    
    # Cleanup
    if _audio:
        _audio.terminate()
    
    print("[INFO] Eos shutting down. Goodbye!")


if __name__ == "__main__":
    main()
