import os
import random
import urllib.request
import requests
import asyncio
import subprocess
import edge_tts
from groq import Groq

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY")
groq_client = Groq(api_key=GROQ_API_KEY)

FONT_PATH = "Montserrat-ExtraBold.ttf"

def ensure_font_exists():
    """Downloads Montserrat ExtraBold for clean, mobile-friendly typography."""
    if not os.path.exists(FONT_PATH):
        try:
            url = "https://github.com/google/fonts/raw/main/ofl/montserrat/Montserrat-ExtraBold.ttf"
            urllib.request.urlretrieve(url, FONT_PATH)
            print("Downloaded Montserrat font successfully.")
        except Exception as e:
            print(f"Failed to download font: {e}")

ensure_font_exists()

def get_active_groq_model() -> str:
    """Dynamically fetches active text models from Groq API."""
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

def fetch_background_video(topic: str):
    """Fetches a free vertical stock background video from Pexels based on topic keywords."""
    if not PEXELS_API_KEY:
        print("No PEXELS_API_KEY set. Falling back to solid color background.")
        return None
        
    # Extract first few keywords to query Pexels
    search_words = topic.replace("-", " ").replace(":", " ").split()[:3]
    query = " ".join(search_words) if search_words else "abstract motion"
    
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
        print(f"Pexels fetch failed for query '{query}': {e}")
    return None

def create_srt_subtitles(script: str, srt_path="captions.srt"):
    """Generates an SRT subtitle file split into high-impact 3-word chunks."""
    words = script.split()
    chunk_size = 3
    chunks = [" ".join(words[i:i+chunk_size]) for i in range(0, len(words), chunk_size)]
    if not chunks:
        chunks = [script]
    
    time_per_chunk = 1.15
    
    with open(srt_path, "w", encoding="utf-8") as f:
        for idx, chunk in enumerate(chunks):
            start = idx * time_per_chunk
            end = start + time_per_chunk
            
            start_str = f"00:00:{int(start):02d},{int((start%1)*1000):03d}"
            end_str = f"00:00:{int(end):02d},{int((end%1)*1000):03d}"
            
            f.write(f"{idx + 1}\n")
            f.write(f"{start_str} --> {end_str}\n")
            f.write(f"{chunk.upper()}\n\n")

def render_video_sync(script: str, audio_path: str, topic: str) -> str:
    """Executes direct FFmpeg rendering for maximum performance on free hosting tiers."""
    bg_url = fetch_background_video(topic)
    bg_file = "bg_temp.mp4"
    
    if bg_url:
        try:
            bg_req = requests.get(bg_url, stream=True, timeout=10)
            with open(bg_file, "wb") as f:
                for chunk in bg_req.iter_content(chunk_size=1024*1024):
                    f.write(chunk)
        except Exception as e:
            print(f"Failed downloading Pexels video stream: {e}")
            bg_url = None

    # Fallback to dark canvas if Pexels video is unavailable
    if not bg_url or not os.path.exists(bg_file):
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x0f172a:s=720x1280:r=15",
            "-t", "15", bg_file
        ], check=True)

    create_srt_subtitles(script)
    video_path = "final_post.mp4"

    # Centered, large yellow captions with thick black outlines
    font_option = f"Fontfile='{FONT_PATH}':" if os.path.exists(FONT_PATH) else ""
    vf_filter = (
        f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,"
        f"subtitles=captions.srt:force_style='{font_option}FontSize=32,PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Alignment=2,Bold=1'"
    )

    has_music = os.path.exists("music.mp3")

    if has_music:
        # Mix audio voiceover with background music track at 15% volume
        cmd = [
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", bg_file,
            "-i", audio_path,
            "-stream_loop", "-1", "-i", "music.mp3",
            "-filter_complex", f"[2:a]volume=0.15[bgm];[1:a][bgm]amix=inputs=2:duration=first[a];[0:v]{vf_filter}[v]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "ultrafast",
            "-c:a", "aac", "-shortest",
            "-pix_fmt", "yuv420p",
            video_path
        ]
    else:
        # Single voiceover stream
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
    """Generates script via Groq, voiceover via edge-tts, and renders video via FFmpeg."""
    chosen_model = get_active_groq_model()
    print(f"Selected Groq model: {chosen_model}")

    # Clean and truncate topic string to prevent Groq Error 413 (Request Entity Too Large)
    clean_topic = topic.split("-")[0].strip()[:150]

    system_prompt = (
        "You are a short-form viral video scriptwriter. "
        "Write an engaging 15-second viral Short script about the given topic. "
        "Return ONLY the spoken text."
    )

    response = groq_client.chat.completions.create(
        model=chosen_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Topic: {clean_topic}"}
        ],
        temperature=0.7,
        max_tokens=100
    )

    script = response.choices[0].message.content.strip()

    if not script or len(script) < 10:
        script = f"Here is an important detail about {clean_topic} you should know."

    audio_path = "voiceover.mp3"
    communicate = edge_tts.Communicate(script, "en-US-ChristopherNeural")
    await communicate.save(audio_path)

    video_path = await asyncio.to_thread(render_video_sync, script, audio_path, clean_topic)

    return script, video_path
