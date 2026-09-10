import os
import asyncio
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import discord
from discord.ext import commands
from discord.ui import Button, View

from research import fetch_daily_demand
from generator import create_script_and_audio

# --- Dummy Web Server for Render Keep-Alive ---
class DummyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot status: Active")

def run_dummy_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), DummyHandler)
    server.serve_forever()

threading.Thread(target=run_dummy_server, daemon=True).start()

# --- Discord Bot Setup ---
DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

class ApprovalView(View):
    def __init__(self, video_path: str, script: str):
        super().__init__(timeout=None)
        self.video_path = video_path
        self.script = script

    @discord.ui.button(label="✅ Approve & Post", style=discord.ButtonStyle.green)
    async def approve_callback(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_message("🚀 **Approved!** Publishing video to social platforms...")

    @discord.ui.button(label="❌ Reject", style=discord.ButtonStyle.red)
    async def reject_callback(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_message("🗑️ **Post discarded.**")

@bot.event
async def on_ready():
    print(f"Discord Control Bot is online as {bot.user}")

@bot.command(name="run")
async def run_pipeline(ctx):
    await ctx.send("🔍 **Step 1:** Researching trending topics...")
    try:
        topic = fetch_daily_demand()
    except Exception as e:
        await ctx.send(f"❌ **Error in Step 1 (Research):** `{str(e)}`")
        return

    await ctx.send(f"💡 **Topic Chosen:** {topic}\n⚡ **Step 2:** Generating script, voiceover, and video...")

    try:
        script, video_path = await create_script_and_audio(topic)
        
        embed = discord.Embed(
            title="🤖 AI Video Post Preview",
            description=f"**Script Generated:**\n\n{script}",
            color=discord.Color.blue()
        )
        
        file = discord.File(video_path, filename="final_post.mp4")
        view = ApprovalView(video_path=video_path, script=script)
        await ctx.send(embed=embed, file=file, view=view)

    except Exception as e:
        await ctx.send(f"❌ **Error in Step 2 (Generator/FFmpeg):**\n```\n{str(e)}\n```")

if __name__ == "__main__":
    bot.run(DISCORD_TOKEN)
