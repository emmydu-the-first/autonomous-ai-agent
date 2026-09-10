async def create_script_and_audio(topic: str):
    # 1. Dynamically identify an active model
    chosen_model = get_active_groq_model()
    print(f"Selected Groq model for generation: {chosen_model}")

    # 2. Generate Script via Groq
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

    # Safety check: ensure script is valid text
    if not script or len(script) < 10:
        script = f"Here is an interesting insight about {topic}. Stay tuned for more daily updates!"

    # 3. Generate Voiceover via Edge-TTS
    audio_path = "voiceover.mp3"
    communicate = edge_tts.Communicate(script, "en-US-ChristopherNeural")
    await communicate.save(audio_path)

    # 4. Render Video Non-blockingly
    video_path = await asyncio.to_thread(render_video_sync, script, audio_path)

    return script, video_path
