import discord
from discord.ext import commands
from discord import app_commands
import datetime
import database
from utils_image import build_proposal_image, fetch_and_cache

class ProposeView(discord.ui.View):
    def __init__(self, proposer: discord.Member, target: discord.Member, ring_name: str, bot):
        super().__init__(timeout=60)
        self.proposer = proposer
        self.target = target
        self.ring_name = ring_name
        self.bot = bot
        self.accepted = False

    @discord.ui.button(label="Accept", style=discord.ButtonStyle.success)
    async def accept(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.target.id:
            await interaction.response.send_message("This proposal is not for you!", ephemeral=True)
            return

        await interaction.response.defer()

        self.accepted = True
        
        # Database transaction
        # 1. Remove ring from proposer
        success = database.remove_item(self.proposer.id, self.ring_name, 1)
        if not success:
            await interaction.followup.send("Wait! The ring is gone! (Or someone cheated?)", ephemeral=True)
            return
            
        # 2. Set partners
        database.set_partner(self.proposer.id, self.target.id, self.ring_name)
        
        for item in self.children:
            item.disabled = True
            
        await interaction.edit_original_response(content=f"💖 **{self.target.name}** accepted **{self.proposer.name}**'s proposal!", view=self)
        self.stop()

    @discord.ui.button(label="Reject", style=discord.ButtonStyle.danger)
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.target.id:
            await interaction.response.send_message("This proposal is not for you!", ephemeral=True)
            return

        await interaction.response.defer()

        for item in self.children:
            item.disabled = True
            
        await interaction.edit_original_response(content=f"💔 **{self.target.name}** rejected the proposal.", view=self)
        self.stop()

class Marriage(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="propose", description="Propose to another user!")
    async def propose(self, interaction: discord.Interaction, target: discord.Member):
        await interaction.response.defer()
        
        if target.id == interaction.user.id:
            await interaction.followup.send("You can't marry yourself!", ephemeral=True)
            return
        if target.bot:
            await interaction.followup.send("You can't marry a bot! (Even if we are cute)", ephemeral=True)
            return

        user_id = interaction.user.id
        
        # correct query checks
        proposer_data = database.get_user(user_id)
        target_data = database.get_user(target.id)
        
        if proposer_data.get("partner_id"):
            await interaction.followup.send("You are already married! Scandalous.", ephemeral=True)
            return
        if target_data.get("partner_id"):
            await interaction.followup.send(f"**{target.name}** is already taken.", ephemeral=True)
            return
            
        # Check inventory for ring
        inventory = database.get_inventory(user_id)
        # Assuming ring_special type items are consistent
        SPECIAL_RINGS = ["Silver Band", "Gold Ring", "Diamond Ring", "Eternity Band", "Soulbound Ring"]
        
        # Find best ring or let user choose? For simplicity, auto-pick best or just check if ANY exists
        # Let's find any.
        found_ring = None
        for name, qty in inventory:
            # We need to know if it's a ring. 
            # In shop.py we check against the list. 
            # Since I don't import ITEMS here, I rely on the name list above.
            if name in SPECIAL_RINGS:
                found_ring = name
                break
                
        if not found_ring:
            await interaction.followup.send("You need an **Engagement Ring** to propose! Buy one in the `/shop`.", ephemeral=True)
            return

        # Defer and Build Image (Already deferred)
        
        p1_path = await fetch_and_cache(None, interaction.user.display_avatar.url)
        p2_path = await fetch_and_cache(None, target.display_avatar.url)
        
        image_io = build_proposal_image(
            {"name": interaction.user.name, "avatar_path": p1_path},
            {"name": target.name, "avatar_path": p2_path},
            ring_name=found_ring
        )
        file = discord.File(fp=image_io, filename="proposal.png")

        # Send proposal
        view = ProposeView(interaction.user, target, found_ring, self.bot)
        
        embed = discord.Embed(title="Marriage Proposal", description=f"**{target.mention}**, **{interaction.user.name}** is proposing to you!", color=discord.Color.magenta())
        embed.set_image(url="attachment://proposal.png")
        
        await interaction.followup.send(embed=embed, file=file, view=view)

    @app_commands.command(name="partner", description="View your relationship status.")
    async def partner(self, interaction: discord.Interaction):
        user_id = interaction.user.id
        data = database.get_user(user_id)
        partner_id = data.get("partner_id")
        
        if not partner_id:
            await interaction.response.send_message("You are currently single.", ephemeral=True)
            return
            
        partner_user = await self.bot.fetch_user(partner_id)
        ring_name = data.get("ring_used")
        marriage_date_str = data.get("marriage_date")
        
        days_married = 0
        if marriage_date_str:
            d = datetime.datetime.fromisoformat(marriage_date_str)
            days_married = (datetime.datetime.now() - d).days
            
        embed = discord.Embed(title="💖 Relationship Status", color=discord.Color.pink())
        embed.add_field(name="Partner", value=f"{partner_user.name}", inline=True)
        embed.add_field(name="Ring", value=f"{ring_name}", inline=True)
        embed.add_field(name="Together For", value=f"{days_married} days", inline=False)
        
        if partner_user.avatar:
            embed.set_thumbnail(url=partner_user.avatar.url)
            
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="divorce", description="Divorce your current partner.")
    async def divorce(self, interaction: discord.Interaction):
        user_id = interaction.user.id
        data = database.get_user(user_id)
        
        if not data.get("partner_id"):
            await interaction.response.send_message("You aren't married.", ephemeral=True)
            return
            
        database.divorce_user(user_id)
        await interaction.response.send_message("💔 You are now divorced.", ephemeral=True)

async def setup(bot):
    await bot.add_cog(Marriage(bot))
