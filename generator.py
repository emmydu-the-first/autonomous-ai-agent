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

def get_active_groq_model() -> str:
    """Dynamically fetches active text-generation models from Groq API, ignoring classification models."""
    try:
        models_data = groq_client.models.list()
        
        # Exclude audio, whisper, prompt-guard, safeguard, or moderation models
        ignored_keywords = ["guard", "whisper", "safeguard", "embed", "orpheus", "moderation"]
        
        active_chat_models = [
            m.id for m in models_data.data 
            if getattr(m, 'active', True) and not any(k in m.id.lower() for k in ignored_keywords)
        ]
        
        print(f"Discovered active chat models: {active_chat_models}")
        
        # Priority check for general generation models
        for m in active_chat_models:
            if "llama-3.3-70b" in m.lower() or "llama-3.1-8b" in m.lower() or "mixtral" in m.lower():
                return m
        
        if active_chat_models:
            return active_chat_models[0]
            
    except Exception as e:
        print(f"Failed to dynamically fetch Groq models: {e}")
    
    # Safe fallback default
    return os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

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

def render_video_sync(script: str, audio_path: str) -> str:
    """Synchronous CPU video rendering function run in a background thread."""
    audio = AudioFileClip(audio_path)
    duration = audio.duration
    fps = 8
    
    frame = create_text_frame(script)
    frames = [frame] * int(duration * fps)
    
    video = ImageSequenceClip(frames, fps=fps).set_audio(audio)
    video_path = "final_post.mp4"
    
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
    # 1. Dynamically identify an active chat model
    chosen_model = get_active_groq_model()
    print(f"Selected Groq model for generation: {chosen_model}")

    # 2. Generate Script via Groq
    system_prompt = (
        "You are a short-form video scriptwriter. "
        "Write an engaging 20-second viral Short script about the provided topic. "
        "Return ONLY the script text to be spoken aloud. Do not include scene directions, numbers, or meta text."
    )
    
    response = groq_client.chat.completions.create(
        model=chosen_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Topic: {topic}"}
        ],
        temperature=0.7,
        max_tokens=150
    )
    
    script = response.choices[0].message.content.strip()

    if not script or len(script) < 10:
        script = f"Here is an interesting insight about {topic}. Stay tuned for more daily updates!"

    # 3. Generate Voiceover via Edge-TTS
    audio_path = "voiceover.mp3"
    communicate = edge_tts.Communicate(script, "en-US-ChristopherNeural")
    await communicate.save(audio_path)

    # 4. Render Video Non-blockingly
    video_path = await asyncio.to_thread(render_video_sync, script, audio_path)

    return script, video_path
