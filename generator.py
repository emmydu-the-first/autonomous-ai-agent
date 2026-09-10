import os
import random
import urllib.request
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

FONT_PATH = "Montserrat-ExtraBold.ttf"

def ensure_font_exists():
    """Downloads Montserrat ExtraBold for mobile-friendly vertical text."""
    if not os.path.exists(FONT_PATH):
        try:
            url = "https://github.com/google/fonts/raw/main/ofl/montserrat/Montserrat-ExtraBold.ttf"
            urllib.request.urlretrieve(url, FONT_PATH)
            print("Downloaded Montserrat font successfully.")
        except Exception as e:
            print(f"Failed to download font: {e}")

ensure_font_exists()

def get_active_groq_model() -> str:
    try:
        models_data = groq_client.models.list()
        ignored = ["guard", "whisper", "safeguard", "embed", "orpheus", "moderation"]
        active = [m.id for m in models_data.data if getattr(m, 'active', True) and not any(k in m.id.lower() for k in ignored)]
        for m in active:
            if "llama-3.3-70b" in m.lower() or "llama-3.1-8b" in m.lower() or "mixtral" in m.lower():
                return m
        return active[0] if active else "llama-3.3-70b-versatile"
    except Exception as e:
        print(f"Groq lookup error: {e}")
        return "llama-3.3-70b-versatile"

def fetch_background_video(query="abstract dark motion"):
    """Fetches a free portrait stock video from Pexels."""
    if not PEXELS_API_KEY:
        return None
    headers = {"Authorization": PEXELS_API_KEY}
    url = f"https://api.pexels.com/videos/search?query={query}&orientation=portrait&per_page=15"
    try:
        res = requests.get(url, headers=headers, timeout=5).json()
        videos = res.get("videos", [])
        if videos:
            selected = random.choice(videos)
            for file in selected.get("video_files", []):
                if file.get("width") and file["width"] <= 1080:
                    return file["link"]
    except Exception as e:
        print(f"Pexels fetch failed: {e}")
    return None

def create_caption_overlay(text_chunk, width=720, height=1280):
    """Generates horizontal, high-contrast yellow captions centered on a transparent canvas."""
    img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    try:
        font = ImageFont.truetype(FONT_PATH, size=44)
    except Exception:
        font = ImageFont.load_default()

    words = text_chunk.upper().split()
    lines, current_line = [], []
    for word in words:
        current_line.append(word)
        if len(" ".join(current_line)) > 12:
            current_line.pop()
            lines.append(" ".join(current_line))
            current_line = [word]
    if current_line:
        lines.append(" ".join(current_line))

    line_height = 55
    total_text_height = len(lines) * line_height
    start_y = (height - total_text_height) // 2

    # Dark background pill behind captions
    padding = 20
    draw.rectangle([40, start_y - padding, width - 40, start_y + total_text_height + padding], fill=(0, 0, 0, 180))

    y = start_y
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        text_w = bbox[2] - bbox[0]
        x = (width - text_w) // 2

        # Black stroke
        for dx, dy in [(-2, -2), (2, -2), (-2, 2), (2, 2), (0, 2), (0, -2)]:
            draw.text((x + dx, y + dy), line, fill=(0, 0, 0), font=font)

        # Main Yellow Text
        draw.text((x, y), line, fill=(255, 221, 0), font=font)
        y += line_height

    return np.array(img)

def render_video_sync(script: str, audio_path: str) -> str:
    audio = AudioFileClip(audio_path)
    duration = audio.duration

    bg_url = fetch_background_video(query="nature dark motion")
    
    if bg_url:
        try:
            bg_req = requests.get(bg_url, stream=True)
            with open("bg_temp.mp4", "wb") as f:
                for chunk in bg_req.iter_content(chunk_size=1024*1024):
                    f.write(chunk)
            bg_clip = VideoFileClip("bg_temp.mp4").loop(duration=duration)
        except Exception:
            bg_url = None

    if not bg_url:
        img = Image.new('RGB', (720, 1280), color=(15, 23, 42))
        bg_clip = ImageClip(np.array(img)).set_duration(duration)

    # Word-chunked animated overlays
    words = script.split()
    chunk_size = 3
    chunks = [" ".join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)]
    if not chunks:
        chunks = [script]

    chunk_duration = duration / len(chunks)
    caption_clips = []

    for idx, chunk in enumerate(chunks):
        caption_arr = create_caption_overlay(chunk)
        c_clip = (
            ImageClip(caption_arr)
            .set_start(idx * chunk_duration)
            .set_duration(chunk_duration)
        )
        caption_clips.append(c_clip)

    final_video = CompositeVideoClip([bg_clip] + caption_clips, size=(720, 1280)).set_audio(audio)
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
    chosen_model = get_active_groq_model()
    print(f"Selected Groq model: {chosen_model}")

    system_prompt = (
        "You are a viral short-form video scriptwriter. "
        "Write a punchy, high-retention 15-second Short script about the given topic. "
        "Return ONLY the spoken text."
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
        script = f"Here is an important detail about {topic} you should know."

    audio_path = "voiceover.mp3"
    communicate = edge_tts.Communicate(script, "en-US-ChristopherNeural")
    await communicate.save(audio_path)

    video_path = await asyncio.to_thread(render_video_sync, script, audio_path)

    return script, video_path
