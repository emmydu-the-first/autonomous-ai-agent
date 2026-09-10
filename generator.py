import os
import random
import urllib.request
import requests
import asyncio
import subprocess
import edge_tts
from PIL import Image, ImageDraw, ImageFont
from groq import Groq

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

def fetch_background_video(query="nature dark motion"):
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

def create_srt_subtitles(script: str, audio_path: str, srt_path="captions.srt"):
    """Creates a basic timed SRT file split into small digestible chunks."""
    # Estimate total duration or default to ~15s
    words = script.split()
    chunk_size = 3
    chunks = [" ".join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)]
    
    # We estimate ~0.35s per word for timing
    time_per_chunk = 1.2
    
    with open(srt_path, "w", encoding="utf-8") as f:
        for idx, chunk in enumerate(chunks):
            start = idx * time_per_chunk
            end = start + time_per_chunk
            
            start_str = f"00:00:{int(start):02d},{int((start%1)*1000):03d}"
            end_str = f"00:00:{int(end):02d},{int((end%1)*1000):03d}"
            
            f.write(f"{idx + 1}\n")
            f.write(f"{start_str} --> {end_str}\n")
            f.write(f"{chunk.upper()}\n\n")

def render_video_sync(script: str, audio_path: str) -> str:
    bg_url = fetch_background_video()
    bg_file = "bg_temp.mp4"
    
    if bg_url:
        try:
            bg_req = requests.get(bg_url, stream=True)
            with open(bg_file, "wb") as f:
                for chunk in bg_req.iter_content(chunk_size=1024*1024):
                    f.write(chunk)
        except Exception:
            bg_url = None

    # If stock download fails, generate a simple 1080x1920 solid canvas with FFmpeg
    if not bg_url or not os.path.exists(bg_file):
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x0f172a:s=720x1280:r=15",
            "-t", "15", bg_file
        ], check=True)

    create_srt_subtitles(script, audio_path)
    video_path = "final_post.mp4"

    # FFmpeg command: combines video, loops audio, crops to 720x1280, burns subtitles
    font_option = f"Fontfile='{FONT_PATH}':" if os.path.exists(FONT_PATH) else ""
    vf_filter = (
        f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,"
        f"subtitles=captions.srt:force_style='{font_option}FontSize=24,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Alignment=2'"
    )

    cmd = [
        "ffmpeg", "-y",
        "-stream_loop", "-1", "-i", bg_file,
        "-i", audio_path,
        "-vf", vf_filter,
        "-c:v", "libx264", "-preset", "ultrafast",
        "-c:a", "aac", "-shortest",
        "-pix_fmt", "yuv420p",
        video_path
    ]

    subprocess.run(cmd, check=True)
    return video_path

async def create_script_and_audio(topic: str):
    chosen_model = get_active_groq_model()
    print(f"Selected Groq model: {chosen_model}")

    system_prompt = (
        "You are a short-form viral video scriptwriter. "
        "Write an engaging 15-second viral Short script about the given topic. "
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
