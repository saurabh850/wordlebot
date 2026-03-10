import discord
from discord.ext import commands
from discord import app_commands
import random
import datetime
import database

class Economy(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="balance", description="Check your balance.")
    async def balance(self, interaction: discord.Interaction, target: discord.User = None):
        await interaction.response.defer()
        
        if not target:
            target = interaction.user
            
        data = database.get_user(target.id)
        balance = data["balance"]
        
        embed = discord.Embed(title=f"Balance - {target.name}", color=discord.Color.green())
        embed.set_thumbnail(url=target.display_avatar.url)
        embed.add_field(name="Current Funds", value=f"{balance} Shittens", inline=True)
        # Use a coin/gem icon for thumbnail next time if profile pic isn't enough, but user asked for Icons8.
        # But balance is user specific. Avatar is fine? "Each item must be... real external icon...".
        # For balance, maybe a bank icon?
        embed.set_thumbnail(url="https://img.icons8.com/fluency/96/money-bag.png")
        await interaction.followup.send(embed=embed)

    @app_commands.command(name="daily", description="Claim your daily reward.")
    async def daily(self, interaction: discord.Interaction):
        await interaction.response.defer()
        
        user_id = interaction.user.id
        can_claim, time_left = database.can_claim_daily(user_id)
        
        if not can_claim:
            await interaction.followup.send(f"⏳ You have already claimed your daily reward. Try again in **{time_left}**.", ephemeral=True)
            return

        streak = database.get_daily_streak(user_id) + 1
        reward = 100 + (streak * 10) # Base 100 + 10 per streak day
        
        new_balance = database.update_balance(user_id, reward)
        database.set_daily(user_id, streak)
        
        embed = discord.Embed(title="Daily Reward", color=discord.Color.gold())
        embed.set_thumbnail(url="https://img.icons8.com/fluency/96/calendar.png")
        embed.add_field(name="Reward", value=f"{reward} Shittens", inline=True)
        embed.add_field(name="Streak", value=f"{streak} days", inline=True)
        embed.add_field(name="New Balance", value=f"{new_balance} Shittens", inline=True)
        await interaction.followup.send(embed=embed)

    @app_commands.command(name="give", description="Give shittens to another user.")
    @app_commands.describe(amount="Amount to give")
    async def give(self, interaction: discord.Interaction, target: discord.Member, amount: int):
        if amount <= 0:
            await interaction.response.send_message("You can't give zero or negative amounts.", ephemeral=True)
            return
        
        sender_id = interaction.user.id
        sender_data = database.get_user(sender_id)
        
        if sender_data["balance"] < amount:
            await interaction.response.send_message("❌ You don't have enough shittens!", ephemeral=True)
            return
            
        database.update_balance(sender_id, -amount)
        database.update_balance(target.id, amount)
        
        await interaction.response.send_message(f"💸 **{interaction.user.name}** gave **{amount}** Shittens to **{target.name}**!")

    @app_commands.command(name="coinflip", description="Bet on a coin flip.")
    @app_commands.describe(choice="Heads or Tails", amount="Amount to bet")
    @app_commands.choices(choice=[
        app_commands.Choice(name="Heads", value="heads"),
        app_commands.Choice(name="Tails", value="tails")
    ])
    async def coinflip(self, interaction: discord.Interaction, choice: str, amount: int):
        await interaction.response.defer()
        
        if amount <= 0:
            await interaction.followup.send("❌ Bet amount must be positive.", ephemeral=True)
            return
            
        user_id = interaction.user.id
        data = database.get_user(user_id)
        
        if data["balance"] < amount:
            await interaction.followup.send("❌ You don't have enough Shittens!", ephemeral=True)
            return
            
        result = random.choice(["heads", "tails"])
        win = (choice == result)
        
        if win:
            winnings = amount
            database.update_balance(user_id, winnings)
            embed = discord.Embed(title="Coin Flip Result", color=discord.Color.green())
            embed.set_thumbnail(url="https://img.icons8.com/fluency/96/win.png")
            embed.add_field(name="Prediction", value=choice.upper(), inline=True)
            embed.add_field(name="Result", value=result.upper(), inline=True)
            embed.add_field(name="Outcome", value=f"Won {winnings} Shittens", inline=False)
        else:
            database.update_balance(user_id, -amount)
            embed = discord.Embed(title="Coin Flip Result", color=discord.Color.red())
            embed.set_thumbnail(url="https://img.icons8.com/fluency/96/fail.png")
            embed.add_field(name="Prediction", value=choice.upper(), inline=True)
            embed.add_field(name="Result", value=result.upper(), inline=True)
            embed.add_field(name="Outcome", value=f"Lost {amount} Shittens", inline=False)
            
        await interaction.followup.send(embed=embed)

    @app_commands.command(name="money", description="Admin: Add money to a user.")
    @app_commands.describe(target="User to modify", amount="Amount to add (negative to remove)")
    async def money(self, interaction: discord.Interaction, target: discord.Member, amount: int):
        if interaction.user.id != 348734014426841098:
            await interaction.response.send_message("❌ You are not authorized to use this command.", ephemeral=True)
            return
            
        new_bal = database.update_balance(target.id, amount)
        await interaction.response.send_message(f"✅ Adjusted **{target.name}**'s balance by **{amount}**. New Balance: **{new_bal}**", ephemeral=True)


async def setup(bot):
    await bot.add_cog(Economy(bot))
