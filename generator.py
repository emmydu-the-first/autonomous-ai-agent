import os
import edge_tts
from groq import Groq

# Compatible import fallback for MoviePy v1 and v2
try:
    from moviepy.editor import AudioFileClip, ColorClip, CompositeVideoClip
except ImportError:
    from moviepy import AudioFileClip, ColorClip, CompositeVideoClip

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
groq_client = Groq(api_key=GROQ_API_KEY)

async def create_script_and_audio(topic: str):
    # 1. Generate Viral Script
    system_prompt = f"""
    Write a 20-second viral Short script about: '{topic}'.
    Format:
    Hook: Attention grabber
    Tip: 1 direct actionable tip
    CTA: "Check the link in the bio!"
    Keep it under 40 words total.
    """
    
    response = groq_client.chat.completions.create(
        model="llama3-8b-8192",
        messages=[{"role": "user", "content": system_prompt}]
    )
    script = response.choices[0].message.content
    
    # 2. Synthesize Free Neural Audio
    audio_path = "voiceover.mp3"
    communicate = edge_tts.Communicate(script, "en-US-ChristopherNeural")
    await communicate.save(audio_path)
    
    # 3. Assemble Vertical 1080x1920 Video via MoviePy
    audio_clip = AudioFileClip(audio_path)
    duration = audio_clip.duration
    
    # Background (Dark vertical canvas)
    bg_clip = ColorClip(size=(1080, 1920), color=(15, 23, 42), duration=duration)
    
    # Centered Script Caption
    txt_clip = TextClip(
        script, 
        fontsize=45, 
        color='white', 
        size=(900, 1500), 
        method='caption'
    ).set_position('center').set_duration(duration)
    
    # Merge and Export Video File
    video = CompositeVideoClip([bg_clip, txt_clip]).set_audio(audio_clip)
    video_path = "final_post.mp4"
    video.write_videofile(video_path, fps=24, codec="libx264")
    
    return script, video_path
