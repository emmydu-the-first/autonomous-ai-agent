import os
import edge_tts
from groq import Groq

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
groq_client = Groq(api_key=GROQ_API_KEY)

async def create_script_and_audio(topic: str):
    """Generates a viral script and outputs a neural voice MP3."""
    system_prompt = f"""
    You are an autonomous viral social media strategist.
    Write a 30-second Short script (under 50 words) about: '{topic}'.
    Format: Strong Hook -> 1 Actionable Tip -> CTA: "Check the link in the bio to learn more!"
    """
    
    response = groq_client.chat.completions.create(
        model="llama3-8b-8192",
        messages=[{"role": "user", "content": system_prompt}]
    )
    script = response.choices[0].message.content
    
    # Generate Free Neural Audio via Edge-TTS
    audio_file = "voiceover.mp3"
    communicate = edge_tts.Communicate(script, "en-US-ChristopherNeural")
    await communicate.save(audio_file)
    
    return script, audio_file
