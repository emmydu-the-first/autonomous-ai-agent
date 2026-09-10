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
    """Draws vertical text on a clean frame without needing ImageMagick."""
    img = Image.new('RGB', (width, height), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)
    
    # Simple word wrap logic
    words = text.split()
    lines, current_line = [], []
    for word in words:
        current_line.append(word)
        if len(" ".join(current_line)) > 22:
            current_line.pop()
            lines.append(" ".join(current_line))
            current_line = [word]
    lines.append(" ".join(current_line))
    
    # Render centered text lines
    font = ImageFont.load_default()
    y = height // 3
    for line in lines:
        draw.text((width // 10, y), line, fill=(255, 255, 255), font=font)
        y += 60
        
    return np.array(img)

async def create_script_and_audio(topic: str):
    # 1. Generate Short Script
    system_prompt = f"Write a 20-second viral Short script about: '{topic}'. Keep it under 40 words."
    response = groq_client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": system_prompt}]
    )
    script = response.choices[0].message.content

    # 2. Generate TTS Audio
    audio_file = "voiceover.mp3"
    communicate = edge_tts.Communicate(script, "en-US-ChristopherNeural")
    await communicate.save(audio_file)

    # 3. Assemble Video
    audio = AudioFileClip(audio_file)
    duration = audio.duration
    fps = 10
    
    frame = create_text_frame(script)
    frames = [frame] * int(duration * fps)
    
    video = ImageSequenceClip(frames, fps=fps).set_audio(audio)
    video_path = "final_post.mp4"
    video.write_videofile(video_path, codec="libx264", audio_codec="aac")

    return script, video_path
