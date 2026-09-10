import os
import random
import requests
import asyncio
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from groq import Groq

try:
    from moviepy.editor import AudioFileClip, VideoFileClip, ImageClip, CompositeVideoClip
except ImportError:
    from moviepy import AudioFileClip, VideoFileClip, ImageClip, CompositeVideoClip

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY")
groq_client = Groq(api_key=GROQ_API_KEY)

def fetch_background_video(query="abstract motion background"):
    """Fetches a free vertical background video URL from Pexels API."""
    if not PEXELS_API_KEY:
        return None
    headers = {"Authorization": PEXELS_API_KEY}
    url = f"https://api.pexels.com/videos/search?query={query}&orientation=portrait&per_page=15"
    
    try:
        res = requests.get(url, headers=headers, timeout=5).json()
        videos = res.get("videos", [])
        if videos:
            selected = random.choice(videos)
            # Fetch mobile HD file
            video_files = selected.get("video_files", [])
            for file in video_files:
                if file.get("width") and file["width"] <= 1080:
                    return file["link"]
    except Exception as e:
        print(f"Failed to fetch stock video: {e}")
    return None

def draw_caption_card(text, width=720, height=1280):
    """Renders high-contrast bold text with drop-shadow overlay on transparent canvas."""
    img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # Semi-transparent dark overlay pill behind text for legibility
    rect_y1, rect_y2 = height // 3, (height // 3) + 300
    draw.rectangle([40, rect_y1, width - 40, rect_y2], fill=(0, 0, 0, 160))
    
    # Text formatting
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
    y = rect_y1 + 40
    for line in lines:
        # Drop shadow
        draw.text((width // 10 + 2, y + 2), line, fill=(0, 0, 0), font=font)
        # Main text
        draw.text((width // 10, y), line, fill=(255, 215, 0), font=font)
        y += 45
        
    return img

def render_video_sync(script: str, audio_path: str) -> str:
    audio = AudioFileClip(audio_path)
    duration = audio.duration
    
    # 1. Fetch motion background
    bg_url = fetch_background_video(query="abstract luxury business")
    
    if bg_url:
        # Download temp background video file
        bg_req = requests.get(bg_url, stream=True)
        with open("bg_temp.mp4", "wb") as f:
            for chunk in bg_req.iter_content(chunk_size=1024*1024):
                f.write(chunk)
                
        bg_clip = VideoFileClip("bg_temp.mp4").resize(newsize=(720, 1280)).loop(duration=duration)
    else:
        # Fallback dark background
        img = Image.new('RGB', (720, 1280), color=(15, 23, 42))
        bg_clip = ImageClip(np.array(img)).set_duration(duration)

    # 2. Overlay text card
    caption_img = draw_caption_card(script)
    caption_clip = ImageClip(np.array(caption_img)).set_duration(duration)

    # 3. Composite video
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
