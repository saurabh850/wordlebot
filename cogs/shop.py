import discord
from discord.ext import commands
from discord import app_commands
from typing import List, Dict, Tuple
import database
from utils import PaginationView

# --- Item Configuration ---

class Item:
    def __init__(self, name: str, price: int, type: str, stats: Dict[str, int], benefit: str, drawback: str, image_url: str, rarity: str = "Common"):
        self.name = name
        self.price = price
        self.type = type
        self.stats = stats
        self.benefit = benefit
        self.drawback = drawback
        self.image_url = image_url
        self.rarity = rarity

# Rarity Colors
RARITY_COLORS = {
    "Common": discord.Color.light_grey(),
    "Rare": discord.Color.blue(),
    "Epic": discord.Color.purple(),
    "Legendary": discord.Color.gold(),
    "Mythic": discord.Color.red()
}

# Define all items
ITEMS = [
    # Weapons
    Item("Rusty Blade", 500, "weapon", {"attack": 5}, "Cheap starter weapon", "Low damage", "https://img.icons8.com/fluency/96/sword.png", "Common"),
    Item("Iron Longsword", 2000, "weapon", {"attack": 15}, "Solid damage", "Heavy", "https://img.icons8.com/fluency/96/sword.png", "Common"),
    Item("Knight's Saber", 5000, "weapon", {"attack": 30}, "High precision", "Expensive", "https://img.icons8.com/fluency/96/sword.png", "Rare"),
    Item("Shadowfang", 12000, "weapon", {"attack": 50}, "Crit chance boost", "Very Expensive", "https://img.icons8.com/fluency/96/sword.png", "Epic"),
    Item("Dragonfire Greatsword", 50000, "weapon", {"attack": 100}, "Massive damage", "Legendary cost", "https://img.icons8.com/fluency/96/sword.png", "Legendary"),

    # Armor
    Item("Leather Vest", 400, "armor", {"defense": 5}, "Basic protection", "Weak vs magic", "https://img.icons8.com/fluency/96/armor-body.png", "Common"),
    Item("Iron Chestplate", 1800, "armor", {"defense": 15}, "Good defense", "Reduces agility", "https://img.icons8.com/fluency/96/armor-body.png", "Common"),
    Item("Knight Armor", 4500, "armor", {"defense": 25}, "Balanced protection", "Expensive maintenance", "https://img.icons8.com/fluency/96/armor-body.png", "Rare"),
    Item("Phantom Guard", 11000, "armor", {"defense": 45}, "Dodge chance", "Low raw defense", "https://img.icons8.com/fluency/96/armor-body.png", "Epic"),
    Item("Dragon Scale Armor", 48000, "armor", {"defense": 90}, "Ultimate defense", "Extremely heavy", "https://img.icons8.com/fluency/96/armor-body.png", "Legendary"),

    # Rings
    Item("Ring of Luck", 3000, "ring", {"luck": 5}, "Better drops/events", "No combat stats", "https://img.icons8.com/fluency/96/diamond-ring.png", "Rare"),
    Item("Ring of Strength", 3000, "ring", {"attack": 5}, "Bonus damage", "Occupies ring slot", "https://img.icons8.com/fluency/96/diamond-ring.png", "Rare"),
    Item("Ring of Greed", 5000, "ring", {"gold_mult": 10}, "More money from fights", "Take more damage", "https://img.icons8.com/fluency/96/diamond-ring.png", "Epic"),
    Item("Ring of Protection", 4000, "ring", {"defense": 5}, "Bonus defense", "Passive playstyle", "https://img.icons8.com/fluency/96/diamond-ring.png", "Common"),
    Item("Ring of Fortune", 10000, "ring", {"luck": 15}, "High luck boost", "Very pricey", "https://img.icons8.com/fluency/96/diamond-ring.png", "Legendary"),

    # Marriage Rings - distinct icons
    Item("Silver Band", 20000, "ring_special", {}, "Simple engagement ring", "Basic", "https://img.icons8.com/color/96/wedding-ring.png", "Rare"),
    Item("Gold Ring", 50000, "ring_special", {}, "Classic gold ring", "Standard", "https://img.icons8.com/color/96/diamond-ring.png", "Epic"),
    Item("Diamond Ring", 100000, "ring_special", {}, "Sparkling diamond", "Expensive", "https://img.icons8.com/fluency/96/diamond.png", "Legendary"),
    Item("Eternity Band", 500000, "ring_special", {}, "Symbol of forever", "Very Expensive", "https://img.icons8.com/fluency/96/wedding-rings.png", "Mythic"),
    Item("Soulbound Ring", 5000000, "ring_special", {}, "Binds souls together", "God Tier", "https://img.icons8.com/color/96/wedding-rings.png", "Mythic"),

    # Pets
    Item("Kitten", 1000, "pet", {"passive": 1}, "Cute companion", "No combat help", "https://img.icons8.com/fluency/96/cat.png", "Common"),
    Item("Dog", 1500, "pet", {"passive": 2}, "Loyal friend", "Needs food", "https://img.icons8.com/fluency/96/dog.png", "Common"),
    Item("Wolf", 5000, "pet", {"attack": 5}, "Aids in battle", "Wild nature", "https://img.icons8.com/fluency/96/wolf.png", "Rare"),
    Item("Griffin", 15000, "pet", {"attack": 15}, "Flying mount", "Hard to tame", "https://img.icons8.com/color/96/griffin.png", "Epic"),
    Item("Dragon Whelp", 50000, "pet", {"attack": 25}, "Growing dragon", "Burns things", "https://img.icons8.com/fluency/96/dragon.png", "Legendary"),
    Item("Elder Dragon", 500000, "pet", {"attack": 100}, "Living legend", "World ender", "https://img.icons8.com/color/96/fantasy.png", "Mythic"),
    
    # Consumables
    Item("Challenge Scroll", 100, "consumable", {}, "Challenge someone", "One use", "https://img.icons8.com/fluency/96/scroll.png", "Common"),
    Item("Duel Contract", 500, "consumable", {}, "Official duel", "One use", "https://img.icons8.com/fluency/96/scroll.png", "Common"),
    Item("Bounty Token", 1000, "consumable", {}, "Place bounty", "One use", "https://img.icons8.com/fluency/96/scroll.png", "Common"),
    Item("Smoke Bomb", 200, "consumable", {}, "Escape fight", "Cowardly", "https://img.icons8.com/fluency/96/gas-mask.png", "Common"),
    Item("Revival Charm", 5000, "consumable", {}, "Prevent loss penalty", "Rare", "https://img.icons8.com/fluency/96/amulet.png", "Rare"),
]

ITEM_DICT = {i.name.lower(): i for i in ITEMS}

class Shop(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="shop", description="Browse items in the shop.")
    @app_commands.choices(category=[
        app_commands.Choice(name="Weapons", value="weapon"),
        app_commands.Choice(name="Armor", value="armor"),
        app_commands.Choice(name="Rings", value="ring"),
        app_commands.Choice(name="Pets", value="pet"),
        app_commands.Choice(name="Consumables", value="consumable"),
        app_commands.Choice(name="Engagement Rings", value="ring_special"),
    ])
    async def shop(self, interaction: discord.Interaction, category: str = None):
        # Defer immediately to prevent timeout
        await interaction.response.defer()

        if not category:
            # Category Selection View
            embed = discord.Embed(title="The General Store", description="Select a category to browse.", color=discord.Color.gold())
            embed.set_thumbnail(url="https://img.icons8.com/fluency/96/shop.png")
            
            categories = {
                "Weapons": "https://img.icons8.com/fluency/96/sword.png",
                "Armor": "https://img.icons8.com/fluency/96/armor-body.png",
                "Rings": "https://img.icons8.com/fluency/96/diamond-ring.png",
                "Pets": "https://img.icons8.com/fluency/96/dog.png",
                "Consumables": "https://img.icons8.com/fluency/96/scroll.png",
                "Engagement Rings": "https://img.icons8.com/fluency/96/wedding-ring.png"
            }
            
            for name, icon in categories.items():
                embed.add_field(name=name, value="Browse items", inline=True)
            
            embed.set_footer(text="Use /shop [category] to view items.")
            await interaction.followup.send(embed=embed)
            return

        # Filter items
        filtered_items = [i for i in ITEMS if i.type == category]
        
        if not filtered_items:
            await interaction.followup.send("No items found in this category.", ephemeral=True)
            return

        # Pagination View
        view = PaginationView(filtered_items, category=category, title=f"Shop - {category.replace('_', ' ').title()}", user=interaction.user)
        view.update_buttons()
        
        # Get initial page
        embed, file = await view.get_page_content()
        
        await interaction.followup.send(embed=embed, file=file, view=view)

    async def buy_autocomplete(self, interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
        return [
            app_commands.Choice(name=i.name, value=i.name)
            for i in ITEMS if current.lower() in i.name.lower()
        ][:25]

    @app_commands.command(name="buy", description="Buy an item from the shop.")
    @app_commands.autocomplete(item=buy_autocomplete)
    async def buy(self, interaction: discord.Interaction, item: str):
        await interaction.response.defer()
        
        item_obj = ITEM_DICT.get(item.lower())
        if not item_obj:
            await interaction.followup.send("❌ Item not found.", ephemeral=True)
            return

        if item_obj.price <= 0:
             await interaction.followup.send("❌ Cannot buy this item.", ephemeral=True)
             return

        user_data = database.get_user(interaction.user.id)
        if user_data["balance"] < item_obj.price:
            await interaction.followup.send(f"❌ You need **{item_obj.price}** Shittens to buy **{item_obj.name}**!", ephemeral=True)
            return

        database.update_balance(interaction.user.id, -item_obj.price)
        database.add_item(interaction.user.id, item_obj.name, 1)
        
        # Detail Embed for Purchase (Rarity Colored)
        embed = discord.Embed(
            title="Purchase Successful",
            description=f"You purchased **{item_obj.name}** for **{item_obj.price}** Shittens.",
            color=RARITY_COLORS.get(item_obj.rarity, discord.Color.green())
        )
        embed.set_thumbnail(url=item_obj.image_url)
        embed.add_field(name="Item Type", value=item_obj.type.replace('_', ' ').title(), inline=True)
        embed.add_field(name="Rarity", value=item_obj.rarity, inline=True)
        
        await interaction.followup.send(embed=embed)

    @app_commands.command(name="inventory", description="Check your inventory.")
    async def inventory(self, interaction: discord.Interaction):
        await interaction.response.defer()
        
        items = database.get_inventory(interaction.user.id)
        inventory_items = {name: qty for name, qty in items}
        
        if not inventory_items:
            embed = discord.Embed(title=f"🎒 {interaction.user.name}'s Inventory", description="Your inventory is empty. Go to `/shop` to buy items!", color=discord.Color.orange())
            await interaction.followup.send(embed=embed)
            return

        # Convert dict to list of (name, qty) tuples allowed, or retrieve item objects
        data_list = []
        for name, qty in inventory_items.items():
            if name.lower() in ITEM_DICT:
                data_list.append((ITEM_DICT[name.lower()], qty))
            else:
                # Fallback for old items or errors, create a dummy item or skip
                pass
        
        if not data_list:
             # Logic if everything was legacy/invalid, unlikely but...
             embed = discord.Embed(title="Inventory", description="No valid items found in your inventory.", color=discord.Color.red())
             await interaction.followup.send(embed=embed)
             return

        # Pagination View
        view = PaginationView(data_list, category="inventory", title="Inventory", user=interaction.user)
        view.update_buttons()
        
        embed, file = await view.get_page_content()
        await interaction.followup.send(embed=embed, file=file, view=view)

async def setup(bot):
    await bot.add_cog(Shop(bot))
