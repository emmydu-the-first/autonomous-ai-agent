import os
import random
import urllib.request
import requests
import asyncio
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from groq import Groq

# MoviePy imports with fallback
try:
    from moviepy.editor import AudioFileClip, ImageSequenceClip
except ImportError:
    from moviepy import AudioFileClip, ImageSequenceClip

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY")
groq_client = Groq(api_key=GROQ_API_KEY)

FONT_PATH = "bold_font.ttf"

def ensure_font_exists():
    """Downloads Montserrat-ExtraBold locally for viral typography."""
    if not os.path.exists(FONT_PATH):
        try:
            url = "https://github.com/google/fonts/raw/main/ofl/montserrat/Montserrat-ExtraBold.ttf"
            urllib.request.urlretrieve(url, FONT_PATH)
        except Exception as e:
            print(f"Failed to download font: {e}")

ensure_font_exists()

def get_active_groq_model() -> str:
    """Fetches available active LLM models on Groq."""
    try:
        models_data = groq_client.models.list()
        ignored = ["guard", "whisper", "safeguard", "embed", "orpheus", "moderation"]
        active = [m.id for m in models_data.data if getattr(m, 'active', True) and not any(k in m.id.lower() for k in ignored)]
        
        for m in active:
            if "llama-3.3-70b" in m.lower() or "llama-3.1-8b" in m.lower() or "mixtral" in m.lower():
                return m
        return active[0] if active else "llama-3.3-70b-versatile"
    except Exception as e:
        print(f"Groq lookup failed: {e}")
        return "llama-3.3-70b-versatile"

def draw_caption_frame(text_chunk, frame_idx, width=720, height=1280):
    """Generates a fast-rendering RGB image frame with vibrant centered captions."""
    # Create dark gradient background
    img = Image.new('RGB', (width, height), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)
    
    # Load Font
    try:
        font = ImageFont.truetype(FONT_PATH, size=48)
    except Exception:
        font = ImageFont.load_default()

    words = text_chunk.upper().split()
    lines, current_line = [], []
    for word in words:
        current_line.append(word)
        if len(" ".join(current_line)) > 14:
            current_line.pop()
            lines.append(" ".join(current_line))
            current_line = [word]
    if current_line:
        lines.append(" ".join(current_line))

    # Center placement
    line_height = 60
    total_height = len(lines) * line_height
    start_y = (height - total_height) // 2

    # Draw backing box
    padding = 25
    draw.rectangle([30, start_y - padding, width - 30, start_y + total_height + padding], fill=(0, 0, 0))

    y = start_y
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        text_w = bbox[2] - bbox[0]
        x = (width - text_w) // 2

        # Stroke border
        for dx, dy in [(-2, -2), (2, -2), (-2, 2), (2, 2)]:
            draw.text((x + dx, y + dy), line, fill=(0, 0, 0), font=font)

        # High-contrast vibrant text color
        draw.text((x, y), line, fill=(255, 221, 0), font=font)
        y += line_height

    return np.array(img)

def render_video_sync(script: str, audio_path: str) -> str:
    """Fast sequence-based rendering that runs smoothly on Render free tier."""
    audio = AudioFileClip(audio_path)
    duration = audio.duration
    fps = 8
    total_frames = int(duration * fps)

    # Divide script into timed word chunks
    words = script.split()
    chunk_size = 4
    chunks = [" ".join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)]
    if not chunks:
        chunks = [script]

    frames = []
    for f_idx in range(total_frames):
        # Determine current active caption chunk
        progress = f_idx / total_frames
        chunk_idx = min(int(progress * len(chunks)), len(chunks) - 1)
        
        # Draw frame
        frame_array = draw_caption_frame(chunks[chunk_idx], f_idx)
        frames.append(frame_array)

    video = ImageSequenceClip(frames, fps=fps).set_audio(audio)
    video_path = "final_post.mp4"

    video.write_videofile(
        video_path,
        fps=fps,
        codec="libx264",
        audio_codec="aac",
        preset="ultrafast",
        threads=1,
        logger=None
    )
    return video_path

async def create_script_and_audio(topic: str):
    chosen_model = get_active_groq_model()
    print(f"Selected Groq model: {chosen_model}")

    system_prompt = (
        "You are a short-form viral video writer. "
        "Write an engaging 15-second viral Short script about the provided topic. "
        "Return ONLY the spoken words. No meta text."
    )

    response = groq_client.chat.completions.create(
        model=chosen_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Topic: {topic}"}
        ],
        temperature=0.7,
        max_tokens=100
    )

    script = response.choices[0].message.content.strip()

    if not script or len(script) < 10:
        script = f"Here is what you need to know about {topic} today."

    audio_path = "voiceover.mp3"
    communicate = edge_tts.Communicate(script, "en-US-ChristopherNeural")
    await communicate.save(audio_path)

    video_path = await asyncio.to_thread(render_video_sync, script, audio_path)

    return script, video_path
