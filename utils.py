import discord
from discord.ui import View, button
from utils_image import build_page_image_two_items, get_icon_path

class PaginationView(View):
    def __init__(self, data_list, category, title="List", user=None):
        super().__init__(timeout=300)
        self.data_list = data_list
        self.category = category
        self.title = title
        self.user = user
        self.current_page = 0
        self.items_per_page = 2


        self.total_pages = (len(self.data_list) + self.items_per_page - 1) // self.items_per_page

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if self.user and interaction.user.id != self.user.id:
            await interaction.response.send_message("You cannot control this view.", ephemeral=True)
            return False
        return True

    async def get_page_content(self):
        start = self.current_page * self.items_per_page
        end = start + self.items_per_page
        chunk = self.data_list[start:end]


        page_entries = []
        for item, qty in chunk if isinstance(chunk[0], tuple) else [(i, 0) for i in chunk]:


            if isinstance(item, tuple):
                real_item = item[0]
                q_text = f"Qty: {item[1]}"
            else:
                real_item = item
                q_text = None


            icon_path = await get_icon_path(real_item.name, real_item.image_url)

            lines = []
            if q_text: lines.append(q_text)


            for k, v in real_item.stats.items():
                lines.append(f"{k.title()}: +{v}")
            if not real_item.stats:
                lines.append("No Combat Stats")

            entry = {
                "name": real_item.name,
                "rarity": real_item.rarity,
                "price": real_item.price if not q_text else "Owning",
                "icon_path": icon_path,
                "lines": lines + [real_item.benefit]
            }

            if q_text:
                entry["price"] = "Owned"

            page_entries.append(entry)


        image_io = build_page_image_two_items(page_entries)
        filename = f"page_{self.category}_{self.current_page}.png"
        file = discord.File(fp=image_io, filename=filename)

        embed = discord.Embed(
            title=f"{self.title} (Page {self.current_page + 1}/{self.total_pages})",
            color=discord.Color.from_rgb(47, 49, 54)
        )
        embed.set_image(url=f"attachment://{filename}")
        embed.set_footer(text="Strict Visual Mode • No Emojis")

        return embed, file

    def update_buttons(self):
        self.prev_button.disabled = self.current_page == 0
        self.next_button.disabled = self.current_page >= self.total_pages - 1

    @button(label="⬅", style=discord.ButtonStyle.primary)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page = max(0, self.current_page - 1)
        self.update_buttons()
        embed, file = await self.get_page_content()
        await interaction.response.edit_message(embed=embed, attachments=[file], view=self)

    @button(label="➡", style=discord.ButtonStyle.primary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page = min(self.total_pages - 1, self.current_page + 1)
        self.update_buttons()
        embed, file = await self.get_page_content()
        await interaction.response.edit_message(embed=embed, attachments=[file], view=self)

    @button(label="❌", style=discord.ButtonStyle.danger)
    async def close_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.message.delete()
        self.stop()

