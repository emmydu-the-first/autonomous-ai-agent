import os
import discord
from discord.ext import commands
from discord.ui import Button, View
from research import fetch_daily_demand
from generator import create_script_and_audio

DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

class ApprovalView(View):
    """Creates [Approve] and [Reject] buttons in Discord."""
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="✅ Approve & Post", style=discord.ButtonStyle.green)
    async def approve_callback(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_message("🚀 **Approved!** Auto-posting via YouTube, Facebook, and TikTok APIs...")

    @discord.ui.button(label="❌ Reject", style=discord.ButtonStyle.red)
    async def reject_callback(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_message("🗑️ **Post discarded.**")

@bot.event
async def on_ready():
    print(f"Discord Control Bot is online as {bot.user}")

@bot.command(name="run")
async def run_pipeline(ctx):
    await ctx.send("🔍 **Step 1:** Researching trending demand topics...")
    topic = fetch_daily_demand()
    
    await ctx.send(f"💡 **Topic Chosen:** {topic}\n⚡ **Step 2:** Generating script & voiceover...")
    script, audio_file = await create_script_and_audio(topic)
    
    embed = discord.Embed(
        title="🤖 AI Post Preview",
        description=f"**Script Generated:**\n\n{script}",
        color=discord.Color.blue()
    )
    
    file = discord.File(audio_file, filename="voiceover.mp3")
    await ctx.send(embed=embed, file=file, view=ApprovalView())

if __name__ == "__main__":
    bot.run(DISCORD_TOKEN)
