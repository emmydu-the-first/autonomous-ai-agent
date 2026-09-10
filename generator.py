import os
import asyncio
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from groq import Groq

try:
    from moviepy.editor import AudioFileClip, ImageSequenceClip
except ImportError:
    from moviepy import AudioFileClip, ImageSequenceClip

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
groq_client = Groq(api_key=GROQ_API_KEY)

PRIMARY_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
FALLBACK_MODELS = [
    PRIMARY_MODEL,
    "llama-3.3-70b-specdec",
    "llama3-70b-8192",
    "mixtral-8x7b-32768",
    "gemma2-9b-it"
]

def create_text_frame(text, width=720, height=1280):
    """Optimized canvas size (720x1280) for faster CPU rendering on Render."""
    img = Image.new('RGB', (width, height), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)
    
    words = text.split()
    lines, current_line = [], []
    for word in words:
        current_line.append(word)
        if len(" ".join(current_line)) > 18:
            current_line.pop()
            lines.append(" ".join(current_line))
            current_line = [word]
    if current_line:
        lines.append(" ".join(current_line))
    
    font = ImageFont.load_default()
    y = height // 3
    for line in lines:
        draw.text((width // 10, y), line, fill=(255, 255, 255), font=font)
        y += 40
        
    return np.array(img)

def query_groq_with_fallback(system_prompt: str) -> str:
    """Attempts generation across listed models to prevent decommissioning crashes."""
    last_exception = None
    seen = set()
    models_to_try = [m for m in FALLBACK_MODELS if not (m in seen or seen.add(m))]

    for model_name in models_to_try:
        try:
            print(f"Attempting script generation with model: {model_name}")
            response = groq_client.chat.completions.create(
                model=model_name,
                messages=[{"role": "user", "content": system_prompt}]
            )
            return response.choices[0].message.content
        except Exception as e:
            print(f"Model '{model_name}' failed: {e}. Trying fallback...")
            last_exception = e

    raise RuntimeError(f"All Groq model attempts failed. Last error: {last_exception}")

def render_video_sync(script: str, audio_path: str) -> str:
    """Synchronous CPU video rendering function to be run in a background thread."""
    audio = AudioFileClip(audio_path)
    duration = audio.duration
    fps = 8  # Reduced FPS for ultra-fast rendering on Render
    
    frame = create_text_frame(script)
    frames = [frame] * int(duration * fps)
    
    video = ImageSequenceClip(frames, fps=fps).set_audio(audio)
    video_path = "final_post.mp4"
    
    # Render with fast preset and low CPU thread overhead
    video.write_videofile(
        video_path, 
        codec="libx264", 
        audio_codec="aac", 
        preset="ultrafast", 
        threads=1, 
        logger=None
    )
    return video_path

async def create_script_and_audio(topic: str):
    # 1. Generate Script via Groq
    system_prompt = f"Write a concise 20-second viral Short script about: '{topic}'. Keep it under 35 words total."
    script = query_groq_with_fallback(system_prompt)

    # 2. Generate Voiceover via Edge-TTS
    audio_path = "voiceover.mp3"
    communicate = edge_tts.Communicate(script, "en-US-ChristopherNeural")
    await communicate.save(audio_path)

    # 3. Offload Non-blocking Video Rendering
    video_path = await asyncio.to_thread(render_video_sync, script, audio_path)

    return script, video_path
