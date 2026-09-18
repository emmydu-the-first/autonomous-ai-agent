async def create_script_and_audio(topic: str):
    chosen_model = get_active_groq_model()
    print(f"Selected Groq model: {chosen_model}")

    # Truncate topic to avoid sending full scraped pages/payloads to Groq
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
