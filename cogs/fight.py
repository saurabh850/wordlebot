import discord
from discord.ext import commands
from discord import app_commands
import random
import database
from utils_image import build_versus_image, fetch_and_cache


COMBAT_ITEMS = {

    "rusty blade": {"attack": 5},
    "iron longsword": {"attack": 15},
    "knight's saber": {"attack": 30},
    "shadowfang": {"attack": 50},
    "dragonfire greatsword": {"attack": 100},


    "leather vest": {"defense": 5},
    "iron chestplate": {"defense": 15},
    "knight armor": {"defense": 25},
    "phantom guard": {"defense": 45},
    "dragon scale armor": {"defense": 90},


    "ring of strength": {"attack": 5},
    "ring of protection": {"defense": 5},


    "wolf": {"attack": 5},
    "griffin": {"attack": 15},
    "dragon whelp": {"attack": 25},
    "elder dragon": {"attack": 100},
}

def calculate_power(user_id: int):
    inventory = database.get_inventory(user_id)

    attack = 10
    defense = 0


    for name, qty in inventory:
        stats = COMBAT_ITEMS.get(name.lower())
        if stats:
            attack += stats.get("attack", 0) * qty
            defense += stats.get("defense", 0) * qty

    return attack, defense

class FightView(discord.ui.View):
    def __init__(self, challenger: discord.Member, target: discord.Member, wager: int):
        super().__init__(timeout=60)
        self.challenger = challenger
        self.target = target
        self.wager = wager

    @discord.ui.button(label="Accept Fight", style=discord.ButtonStyle.danger)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.target.id:
            await interaction.response.send_message("This isn't your fight!", ephemeral=True)
            return


        challenger_data = database.get_user(self.challenger.id)
        target_data = database.get_user(self.target.id)

        if challenger_data["balance"] < self.wager or target_data["balance"] < self.wager:
            await interaction.response.edit_message(content="Someone went broke before the fight started!", view=None)
            self.stop()
            return


        c_att, c_def = calculate_power(self.challenger.id)
        t_att, t_def = calculate_power(self.target.id)


        c_score = c_att - (t_def * 0.5) + random.randint(0, 50)
        t_score = t_att - (c_def * 0.5) + random.randint(0, 50)


        if c_score >= t_score:
            winner = self.challenger
            loser = self.target
            msg = f"⚔️ **{self.challenger.name}** won the duel!"
        else:
            winner = self.target
            loser = self.challenger
            msg = f"⚔️ **{self.target.name}** won the duel!"


        database.update_balance(winner.id, self.wager)
        database.update_balance(loser.id, -self.wager)

        embed = discord.Embed(title="Fight Result", color=discord.Color.red())
        embed.set_thumbnail(url="https://img.icons8.com/fluency/96/boxing-glove.png")

        embed.add_field(name=self.challenger.name, value=f"Power: {int(c_score)}", inline=True)
        embed.add_field(name=self.target.name, value=f"Power: {int(t_score)}", inline=True)

        if c_score > t_score:
            embed.add_field(name="Winner", value=f"{self.challenger.name} wins {self.wager} Shittens!", inline=False)
        elif t_score > c_score:
            embed.add_field(name="Winner", value=f"{self.target.name} wins {self.wager} Shittens!", inline=False)
        else:
            embed.add_field(name="Result", value="Draw! Wagers returned.", inline=False)

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(embed=embed, view=self)
        self.stop()

    @discord.ui.button(label="Decline", style=discord.ButtonStyle.secondary)
    async def decline(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.target.id:
            return

        for item in self.children:
            item.disabled = True

        await interaction.response.edit_message(content="The fight was declined.", view=self)
        self.stop()

class Fight(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="fight", description="Challenge someone to a fight for money!")
    @app_commands.describe(wager="Amount to bet")
    async def fight(self, interaction: discord.Interaction, target: discord.Member, wager: int):
        if target.id == interaction.user.id or target.bot:
            await interaction.response.send_message("Invalid opponent.", ephemeral=True)
            return

        if wager < 0:
            await interaction.response.send_message("Wager cannot be negative.", ephemeral=True)
            return

        user_data = database.get_user(interaction.user.id)
        if user_data["balance"] < wager:
            await interaction.response.send_message("You don't have enough money to wager that!", ephemeral=True)
            return


        await interaction.response.defer()


        p1_path = await fetch_and_cache(None, interaction.user.display_avatar.url)
        p2_path = await fetch_and_cache(None, target.display_avatar.url)


        image_io = build_versus_image(
            {"name": interaction.user.name, "avatar_path": p1_path},
            {"name": target.name, "avatar_path": p2_path}
        )
        file = discord.File(fp=image_io, filename="vs.png")

        view = FightView(interaction.user, target, wager)
        embed = discord.Embed(title="⚔️ A Challenge Issued!", description=f"**{interaction.user.name}** challenges **{target.mention}** for **{wager}** Shittens!", color=discord.Color.red())
        embed.set_image(url="attachment://vs.png")

        await interaction.followup.send(embed=embed, file=file, view=view)

async def setup(bot):
    await bot.add_cog(Fight(bot))

