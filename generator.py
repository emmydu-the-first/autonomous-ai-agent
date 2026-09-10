import os
import random
import urllib.request
import requests
import asyncio
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from groq import Groq

# Compatibility workaround for MoviePy 1.0.3 + Pillow 10+
if not hasattr(Image, 'ANTIALIAS'):
    Image.ANTIALIAS = getattr(Image, 'LANCZOS', getattr(Image.Resampling, 'LANCZOS', None))

try:
    from moviepy.editor import AudioFileClip, VideoFileClip, ImageClip, CompositeVideoClip
except ImportError:
    from moviepy import AudioFileClip, VideoFileClip, ImageClip, CompositeVideoClip

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY")
groq_client = Groq(api_key=GROQ_API_KEY)

FONT_PATH = "bold_font.ttf"

def ensure_font_exists():
    """Downloads a bold Google Font locally so text renders large and clear."""
    if not os.path.exists(FONT_PATH):
        try:
            url = "https://github.com/google/fonts/raw/main/ofl/montserrat/Montserrat-ExtraBold.ttf"
            urllib.request.urlretrieve(url, FONT_PATH)
            print("Downloaded Montserrat-ExtraBold font successfully.")
        except Exception as e:
            print(f"Failed to download custom font: {e}")

ensure_font_exists()

def get_active_groq_model() -> str:
    """Fetches active text-generation models from Groq API."""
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
        print(f"Failed to fetch Groq models: {e}")
    
    return os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

def fetch_background_video(query="nature dark motion abstract"):
    """Fetches a free vertical stock background video from Pexels API."""
    if not PEXELS_API_KEY:
        print("PEXELS_API_KEY missing in environment variables.")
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

def draw_caption_frame(text_chunk, width=720, height=1280):
    """Renders large, centered, high-contrast viral short captions."""
    img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # Load font with fallback
    try:
        font = ImageFont.truetype(FONT_PATH, size=52)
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

    # Calculate center bounding box
    line_height = 65
    total_text_height = len(lines) * line_height
    start_y = (height - total_text_height) // 2

    # Draw semi-transparent dark backing banner
    padding = 30
    draw.rectangle(
        [30, start_y - padding, width - 30, start_y + total_text_height + padding], 
        fill=(0, 0, 0, 200)
    )

    # Render bold text with outlines
    y = start_y
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        text_w = bbox[2] - bbox[0]
        x = (width - text_w) // 2

        # Stroke outline (Black border)
        for dx, dy in [(-3, -3), (3, -3), (-3, 3), (3, 3), (0, 3), (0, -3), (3, 0), (-3, 0)]:
            draw.text((x + dx, y + dy), line, fill=(0, 0, 0), font=font)

        # Primary Text (Yellow)
        draw.text((x, y), line, fill=(255, 221, 0), font=font)
        y += line_height

    return img

def render_video_sync(script: str, audio_path: str) -> str:
    """Renders video with dynamic captions and stock background."""
    audio = AudioFileClip(audio_path)
    duration = audio.duration

    bg_url = fetch_background_video(query="abstract motion background")
    
    if bg_url:
        try:
            bg_req = requests.get(bg_url, stream=True)
            with open("bg_temp.mp4", "wb") as f:
                for chunk in bg_req.iter_content(chunk_size=1024*1024):
                    f.write(chunk)
            bg_clip = VideoFileClip("bg_temp.mp4").loop(duration=duration)
        except Exception as e:
            print(f"Failed to load downloaded background: {e}")
            bg_url = None

    if not bg_url:
        # Fallback dark background canvas
        img = Image.new('RGB', (720, 1280), color=(15, 23, 42))
        bg_clip = ImageClip(np.array(img)).set_duration(duration)

    # Split script into timed caption chunks (3-4 words per popup)
    words = script.split()
    chunk_size = 4
    chunks = [" ".join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)]
    
    chunk_duration = duration / max(len(chunks), 1)
    caption_clips = []

    for idx, chunk in enumerate(chunks):
        caption_img = draw_caption_frame(chunk)
        start_time = idx * chunk_duration
        c_clip = (
            ImageClip(np.array(caption_img))
            .set_start(start_time)
            .set_duration(chunk_duration)
        )
        caption_clips.append(c_clip)

    final_video = CompositeVideoClip([bg_clip] + caption_clips, size=(720, 1280)).set_audio(audio)
    video_path = "final_post.mp4"

    final_video.write_videofile(
        video_path,
        fps=15,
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
        "You are a short-form video content creator. "
        "Write an intense, highly engaging 15-second viral hook and script about the provided topic. "
        "Return ONLY the spoken words. No scene descriptions or titles."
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
        script = f"Did you know this about {topic}? Here is why it matters today."

    audio_path = "voiceover.mp3"
    communicate = edge_tts.Communicate(script, "en-US-ChristopherNeural")
    await communicate.save(audio_path)

    video_path = await asyncio.to_thread(render_video_sync, script, audio_path)

    return script, video_path
