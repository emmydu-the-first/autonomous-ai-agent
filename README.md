# Autonomous AI Agent

An AI-powered content creation agent that automates the process of discovering trending topics, generating engaging short-form video scripts, producing voiceovers, and rendering ready-to-review videos.

The project combines artificial intelligence, automated research, text-to-speech technology, and video processing into a single workflow controlled through Discord.

## Overview

The Autonomous AI Agent is designed to simplify short-form content creation by bringing multiple production stages together.

Instead of manually researching topics, writing scripts, recording voiceovers, sourcing background footage, and editing videos, users can initiate the workflow through a Discord command.

The agent then handles the production process and delivers a video preview for human review.

## Features

### 1. Automated Topic Research
- Retrieves relevant topics from Google News.
- Checks trending discussions on Reddit.
- Uses discovered topics as input for content generation.
- Includes a fallback topic when external sources are unavailable.

### 2. AI Script Generation
- Uses Groq-powered language models to generate short-form video scripts.
- Dynamically identifies available Groq models.
- Prioritizes supported models based on availability.
- Generates concise scripts designed for approximately 15-second videos.

### 3. Automated Voiceovers
- Integrates Microsoft Edge Text-to-Speech.
- Converts generated scripts into spoken audio.
- Uses natural-sounding neural voices.

### 4. Automated Video Production
- Retrieves relevant portrait-oriented stock footage from Pexels.
- Provides a fallback background when stock footage is unavailable.
- Generates synchronized subtitle segments.
- Uses FFmpeg to render vertical videos.
- Supports optional background music.

### 5. Discord Integration
- Provides a Discord interface for controlling the agent.
- Initiates content production using a simple command.
- Displays generated scripts and video previews.
- Includes approval and rejection buttons for human review.

### 6. Deployment Support
- Includes an HTTP health-check server.
- Supports deployment environments that require a listening web service.
- Uses environment variables for sensitive credentials and configuration.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application logic |
| Discord.py | Discord bot integration |
| Groq API | AI script generation |
| Edge TTS | Voiceover generation |
| Google News | Topic discovery |
| Reddit | Trending discussion discovery |
| Pexels API | Background video sourcing |
| FFmpeg | Video rendering and processing |
| Render | Application hosting |

## Project Structure

```text
autonomous-ai-agent/
│
├── main.py
│   └── Discord bot and workflow orchestration
│
├── research.py
│   └── Automated topic research
│
├── generator.py
│   └── AI script generation, voiceovers,
│       subtitles, and video rendering
│
├── requirements.txt
│   └── Python dependencies
│
└── README.md
    └── Project documentation
```
