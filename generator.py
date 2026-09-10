import os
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

def create_text_frame(text, width=1080, height=1920):
    """Generates video frame image natively without needing ImageMagick."""
    img = Image.new('RGB', (width, height), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)
    
    # Word wrapping for vertical mobile view
    words = text.split()
    lines, current_line = [], []
    for word in words:
        current_line.append(word)
        if len(" ".join(current_line)) > 20:
            current_line.pop()
            lines.append(" ".join(current_line))
            current_line = [word]
    if current_line:
        lines.append(" ".join(current_line))
    
    # Render centered text
    font = ImageFont.load_default()
    y = height // 3
    for line in lines:
        draw.text((width // 10, y), line, fill=(255, 255, 255), font=font)
        y += 60
        
    return np.array(img)

async def create_script_and_audio(topic: str):
    # 1. Generate Script via Groq
    system_prompt = f"Write a concise 20-second viral Short script about: '{topic}'. Keep it under 40 words total."
    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": system_prompt}]
    )
    script = response.choices[0].message.content

    # 2. Generate Voiceover via Edge-TTS
    audio_path = "voiceover.mp3"
    communicate = edge_tts.Communicate(script, "en-US-ChristopherNeural")
    await communicate.save(audio_path)

    # 3. Create MP4 Video File via MoviePy & PIL
    audio = AudioFileClip(audio_path)
    duration = audio.duration
    fps = 10
    
    frame = create_text_frame(script)
    frames = [frame] * int(duration * fps)
    
    video = ImageSequenceClip(frames, fps=fps).set_audio(audio)
    video_path = "final_post.mp4"
    video.write_videofile(video_path, codec="libx264", audio_codec="aac")

    return script, video_path
