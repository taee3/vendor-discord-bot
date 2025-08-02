import discord
import asyncio
from datetime import datetime, timedelta
import pytz
import os

TOKEN = os.getenv("TOKEN")

MST = pytz.timezone('US/Arizona')
vendor_origin = MST.localize(datetime(2025, 7, 10, 17, 0, 0))
reset_interval = timedelta(hours=20)

intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
client = discord.Client(intents=intents)

created_channels = {}

async def send_reset_mention(channel):
    await channel.send("@blackmarket 🔁 Vendor has just reset!")

def get_time_until_next_reset():
    now = datetime.now(MST)
    time_diff = now - vendor_origin
    resets_passed = int(time_diff.total_seconds() // reset_interval.total_seconds())
    next_reset = vendor_origin + reset_interval * (resets_passed + 1)
    remaining = next_reset - now

    hours, remainder = divmod(int(remaining.total_seconds()), 3600)
    minutes = remainder // 60
    return hours, minutes, next_reset

async def send_reset_update(channel):
    hours, minutes, _ = get_time_until_next_reset()
    await channel.send(f'🔁 Vendor next reset in **{hours} hours {minutes} minutes**.')

async def vendor_reset_scheduler():
    await client.wait_until_ready()
    while not client.is_closed():
        now = datetime.now(MST)
        time_diff = now - vendor_origin
        resets_passed = int(time_diff.total_seconds() // reset_interval.total_seconds())

        for guild_id, channel_id in created_channels.items():
            channel = client.get_channel(channel_id)
            if channel is None:
                continue

            if not hasattr(vendor_reset_scheduler, 'last_reset_numbers'):
                vendor_reset_scheduler.last_reset_numbers = {}
            last_reset_number = vendor_reset_scheduler.last_reset_numbers.get(guild_id, -1)

            if resets_passed != last_reset_number:
                vendor_reset_scheduler.last_reset_numbers[guild_id] = resets_passed
                await send_reset_mention(channel)

        await asyncio.sleep(30)

@client.event
async def on_ready():
    print(f'Logged in as {client.user}')
    client.loop.create_task(vendor_reset_scheduler())

@client.event
async def on_guild_join(guild):
    channel = guild.system_channel or next((c for c in guild.text_channels if c.permissions_for(guild.me).send_messages), None)
    if channel:
        await channel.send(
            f"Hi! I just joined. To set up vendor updates, please type `!createchannel` to create the channel I will use."
        )

@client.event
async def on_message(message):
    if message.author == client.user:
        return
    if message.guild is None:
        return

    if message.content.lower() == '!createchannel':
        if message.guild.id in created_channels:
            await message.channel.send("Channel is already created!")
            return
        try:
            channel = await message.guild.create_text_channel('vendor-updates')
            created_channels[message.guild.id] = channel.id
            await message.channel.send(f"Created channel {channel.mention}. I will listen for commands here.")
        except Exception as e:
            await message.channel.send(f"Failed to create channel: {e}")
        return

    if message.guild.id in created_channels and message.channel.id == created_channels[message.guild.id]:
        if message.content.startswith('!blackmarket'):
            await send_reset_update(message.channel)

client.run(TOKEN)