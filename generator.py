import os
import random
import requests
import asyncio
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from groq import Groq

# Compatibility layer for MoviePy v1 and v2
try:
    from moviepy.editor import AudioFileClip, VideoFileClip, ImageClip, CompositeVideoClip
except ImportError:
    from moviepy import AudioFileClip, VideoFileClip, ImageClip, CompositeVideoClip

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY")
groq_client = Groq(api_key=GROQ_API_KEY)

def get_active_groq_model() -> str:
    """Dynamically fetches active text-generation models from Groq API, ignoring guardrail/classification models."""
    try:
        models_data = groq_client.models.list()
        ignored_keywords = ["guard", "whisper", "safeguard", "embed", "orpheus", "moderation"]
        
        active_chat_models = [
            m.id for m in models_data.data 
            if getattr(m, 'active', True) and not any(k in m.id.lower() for k in ignored_keywords)
        ]
        
        for m in active_chat_models:
            if "llama-3.3-70b" in m.lower() or "llama-3.1-8b" in m.lower() or "mixtral" in m.lower():
                return m
        
        if active_chat_models:
            return active_chat_models[0]
            
    except Exception as e:
        print(f"Failed to dynamically fetch Groq models: {e}")
    
    return os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

def fetch_background_video(query="abstract luxury business"):
    """Fetches a free vertical background video from Pexels API."""
    if not PEXELS_API_KEY:
        print("PEXELS_API_KEY not found in environment variables. Falling back to color background.")
        return None
        
    headers = {"Authorization": PEXELS_API_KEY}
    url = f"https://api.pexels.com/videos/search?query={query}&orientation=portrait&per_page=15"
    
    try:
        res = requests.get(url, headers=headers, timeout=5).json()
        videos = res.get("videos", [])
        if videos:
            selected = random.choice(videos)
            video_files = selected.get("video_files", [])
            for file in video_files:
                if file.get("width") and file["width"] <= 1080:
                    return file["link"]
    except Exception as e:
        print(f"Failed to fetch stock video from Pexels: {e}")
    return None

def draw_caption_card(text, width=720, height=1280):
    """Renders formatted text with a dark backing box for legibility."""
    img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # Semi-transparent dark background card
    rect_y1, rect_y2 = height // 3, (height // 3) + 320
    draw.rectangle([40, rect_y1, width - 40, rect_y2], fill=(0, 0, 0, 180))
    
    # Text wrapping
    words = text.split()
    lines, current_line = [], []
    for word in words:
        current_line.append(word)
        if len(" ".join(current_line)) > 16:
            current_line.pop()
            lines.append(" ".join(current_line))
            current_line = [word]
    if current_line:
        lines.append(" ".join(current_line))
        
    font = ImageFont.load_default()
    y = rect_y1 + 35
    for line in lines:
        # Subtle shadow + yellow primary text
        draw.text((width // 10 + 2, y + 2), line, fill=(0, 0, 0), font=font)
        draw.text((width // 10, y), line, fill=(255, 215, 0), font=font)
        y += 45
        
    return img

def render_video_sync(script: str, audio_path: str) -> str:
    """Synchronously renders the background video and audio overlay."""
    audio = AudioFileClip(audio_path)
    duration = audio.duration
    
    bg_url = fetch_background_video(query="finance motivation dark")
    
    if bg_url:
        bg_req = requests.get(bg_url, stream=True)
        with open("bg_temp.mp4", "wb") as f:
            for chunk in bg_req.iter_content(chunk_size=1024*1024):
                f.write(chunk)
                
        bg_clip = VideoFileClip("bg_temp.mp4").resize(newsize=(720, 1280)).loop(duration=duration)
    else:
        img = Image.new('RGB', (720, 1280), color=(15, 23, 42))
        bg_clip = ImageClip(np.array(img)).set_duration(duration)

    caption_img = draw_caption_card(script)
    caption_clip = ImageClip(np.array(caption_img)).set_duration(duration)

    final_video = CompositeVideoClip([bg_clip, caption_clip]).set_audio(audio)
    video_path = "final_post.mp4"
    
    final_video.write_videofile(
        video_path, 
        fps=12, 
        codec="libx264", 
        audio_codec="aac", 
        preset="ultrafast",
        threads=1,
        logger=None
    )
    return video_path

async def create_script_and_audio(topic: str):
    """Main pipeline call required by main.py"""
    chosen_model = get_active_groq_model()
    print(f"Selected Groq model for generation: {chosen_model}")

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

    audio_path = "voiceover.mp3"
    communicate = edge_tts.Communicate(script, "en-US-ChristopherNeural")
    await communicate.save(audio_path)

    video_path = await asyncio.to_thread(render_video_sync, script, audio_path)

    return script, video_path
