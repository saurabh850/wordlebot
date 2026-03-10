import os
import hashlib
import aiohttp
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

CACHE_DIR = "icon_cache"
os.makedirs(CACHE_DIR, exist_ok=True)

# Default font handling - try to find a system font or use default
try:
    # Try a standard font if available, or load default
    # Valid on Windows usually
    FONT_REGULAR = ImageFont.truetype("arial.ttf", 16)
    FONT_BOLD = ImageFont.truetype("arialbd.ttf", 20) 
    FONT_TITLE = ImageFont.truetype("arialbd.ttf", 24)
except IOError:
    FONT_REGULAR = ImageFont.load_default()
    FONT_BOLD = ImageFont.load_default()
    FONT_TITLE = ImageFont.load_default()

async def fetch_icon_url_from_icons8(session, keyword):
    # Basic Icons8 search or predictable URL
    # Using 'fluency' style as requested/used previously
    sanitized = keyword.lower().replace(" ", "-")
    return f"https://img.icons8.com/fluency/96/{sanitized}.png"

async def fetch_and_cache(session, url):
    if not url:
        return None
        
    h = hashlib.sha1(url.encode()).hexdigest()
    path = os.path.join(CACHE_DIR, f"{h}.png")
    
    if os.path.exists(path):
        return path
        
    # If session is None, create a temporary one
    local_session = False
    if session is None:
        session = aiohttp.ClientSession()
        local_session = True
        
    try:
        async with session.get(url) as resp:
            if resp.status != 200:
                print(f"Failed to fetch {url}: {resp.status}")
                return None
            data = await resp.read()
            with open(path, "wb") as f:
                f.write(data)
        return path
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None
    finally:
        if local_session:
            await session.close()

async def get_icon_path(name, specific_url=None):
    async with aiohttp.ClientSession() as session:
        url = specific_url
        if not url:
            url = await fetch_icon_url_from_icons8(session, name)
            
        path = await fetch_and_cache(session, url)
        # Verify it's a valid image
        if path:
            try:
                with Image.open(path) as img:
                    img.verify()
                return path
            except Exception:
                print(f"Invalid image file: {path}")
                return None
        return None

def build_page_image_two_items(item_entries):
    """
    item_entries: list of dicts: { "name":..., "rarity":..., "price":..., "icon_path":... , "lines": [...] }
    """
    W, H = 900, 420
    # Background color: Dark Discord-like
    BG_COLOR = (47, 49, 54, 255) 
    CARD_BG = (54, 57, 63, 255)
    TEXT_COLOR = (220, 221, 222, 255)
    SUBTEXT_COLOR = (185, 187, 190, 255)
    PRICE_COLOR = (255, 215, 0, 255) # Gold

    canvas = Image.new("RGBA", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(canvas)

    def draw_item(y_top, item):
        # Draw Card Background
        # draw.rectangle((10, y_top, W-10, y_top+190), fill=CARD_BG, outline=(32,34,37), width=2) # Simple card bg
        
        # Icon
        icon_path = item.get("icon_path")
        if icon_path and os.path.exists(icon_path):
            try:
                icon = Image.open(icon_path).convert("RGBA").resize((128,128))
                canvas.paste(icon, (32, y_top+31), icon)
            except Exception:
                pass # Fail silently, show blank
        else:
            # Draw placeholder box
            draw.rectangle((32, y_top+31, 32+128, y_top+31+128), outline=SUBTEXT_COLOR, width=1)
            draw.text((32+10, y_top+80), "No Image", font=FONT_REGULAR, fill=SUBTEXT_COLOR)

        # Text Positioning
        x_text = 32 + 128 + 32
        
        # Title & Rarity
        title_text = f"{item['name']} [{item['rarity']}]"
        draw.text((x_text, y_top+30), title_text, font=FONT_TITLE, fill=(255, 255, 255))
        
        # Price
        draw.text((x_text, y_top+65), f"Price: {item['price']} Shittens", font=FONT_BOLD, fill=PRICE_COLOR)
        
        # Stats / Lines
        current_y = y_top + 95
        for line in item.get("lines", []):
            draw.text((x_text, current_y), f"• {line}", font=FONT_REGULAR, fill=SUBTEXT_COLOR)
            current_y += 22

    # Draw first item
    if len(item_entries) > 0:
        draw_item(10, item_entries[0])
        
    # Divider
    if len(item_entries) > 1:
        draw.line((40, H//2, W-40, H//2), fill=(70,70,70), width=2)
        draw_item(H//2 + 10, item_entries[1])

    bio = BytesIO()
    canvas.save(bio, "PNG")
    bio.seek(0)
    return bio

def build_versus_image(p1_data, p2_data):
    """
    p1_data, p2_data: dicts with "name", "avatar_url" (or path)
    """
    W, H = 900, 400
    BG_COLOR = (47, 49, 54, 255) 
    
    canvas = Image.new("RGBA", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(canvas)
    
    # Load Avatars
    def load_avatar(path_or_url):
        if not path_or_url: return None
        if os.path.exists(path_or_url):
            try:
                return Image.open(path_or_url).convert("RGBA").resize((180, 180))
            except: pass
        return None

    av1 = load_avatar(p1_data.get("avatar_path"))
    av2 = load_avatar(p2_data.get("avatar_path"))
    
    # Positioning
    # P1 Left
    if av1:
        canvas.paste(av1, (80, 110), av1)
        
    # P2 Right
    if av2:
        canvas.paste(av2, (W-80-180, 110), av2)
        
    # VS Text
    draw.text((W//2 - 40, H//2 - 30), "VS", font=FONT_TITLE, fill=(231, 76, 60, 255))
    
    # Names
    draw.text((80, 300), p1_data["name"], font=FONT_BOLD, fill=(255, 255, 255))
    draw.text((W-80-180, 300), p2_data["name"], font=FONT_BOLD, fill=(255, 255, 255))
    
    bio = BytesIO()
    canvas.save(bio, "PNG")
    bio.seek(0)
    return bio

def build_proposal_image(p1_data, p2_data, ring_name="Ring"):
    """
    p1_data, p2_data: dicts with "name", "avatar_path"
    """
    W, H = 900, 400
    BG_COLOR = (54, 30, 40, 255) # Dark Pinkish

    canvas = Image.new("RGBA", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(canvas)
    
    # Load Avatars
    def load_avatar(path_or_url):
        if not path_or_url: return None
        if os.path.exists(path_or_url):
            try:
                return Image.open(path_or_url).convert("RGBA").resize((180, 180))
            except: pass
        return None

    av1 = load_avatar(p1_data.get("avatar_path"))
    av2 = load_avatar(p2_data.get("avatar_path"))
    
    # Positioning
    if av1: canvas.paste(av1, (80, 110), av1)
    if av2: canvas.paste(av2, (W-80-180, 110), av2)
        
    # Text
    draw.text((W//2 - 60, H//2 - 30), "PROPOSAL", font=FONT_TITLE, fill=(255, 105, 180, 255))
    draw.text((W//2 - 40, H//2 + 10), f"with {ring_name}", font=FONT_REGULAR, fill=(200, 200, 200, 255))
    
    # Names
    draw.text((80, 300), p1_data["name"], font=FONT_BOLD, fill=(255, 255, 255))
    draw.text((W-80-180, 300), p2_data["name"], font=FONT_BOLD, fill=(255, 255, 255))
    
    bio = BytesIO()
    canvas.save(bio, "PNG")
    bio.seek(0)
    return bio
