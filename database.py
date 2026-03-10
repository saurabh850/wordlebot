import sqlite3
from typing import List, Tuple, Optional
import datetime

DB_FILE = "bot_database.db"

def get_connection():
    return sqlite3.connect(DB_FILE)

def initialize_database():
    conn = get_connection()
    c = conn.cursor()
    
    # Users Table
    # Stores balance, daily streak info, and marriage info
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            balance INTEGER DEFAULT 1000,
            last_daily TEXT,
            daily_streak INTEGER DEFAULT 0,
            partner_id INTEGER,
            marriage_date TEXT,
            ring_used TEXT
        )
    """)

    # Inventory Table
    # Stores items owned by users
    c.execute("""
        CREATE TABLE IF NOT EXISTS inventory (
            user_id INTEGER,
            item_name TEXT,
            quantity INTEGER DEFAULT 1,
            equipped BOOLEAN DEFAULT 0,
            PRIMARY KEY (user_id, item_name)
        )
    """)

    conn.commit()
    conn.close()

# --- User Management ---

def get_user(user_id: int) -> dict:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    
    if row is None:
        # Create new user with default 1000 shittens
        c.execute("INSERT INTO users (user_id, balance) VALUES (?, 1000)", (user_id,))
        conn.commit()
        # Fetch again
        c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = c.fetchone()
    
    conn.close()
    
    # Map row to dict for easier usage
    # Columns: user_id, balance, last_daily, daily_streak, partner_id, marriage_date, ring_used
    return {
        "user_id": row[0],
        "balance": row[1],
        "last_daily": row[2],
        "daily_streak": row[3],
        "partner_id": row[4],
        "marriage_date": row[5],
        "ring_used": row[6]
    }

def update_balance(user_id: int, amount: int) -> int:
    """Updates balance by amount (can be negative). Returns new balance."""
    conn = get_connection()
    c = conn.cursor()
    
    # Ensure user exists
    get_user(user_id)
    
    c.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id))
    conn.commit()
    
    c.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
    new_balance = c.fetchone()[0]
    conn.close()
    return new_balance

def set_daily(user_id: int, streak: int):
    now = datetime.datetime.now().isoformat()
    conn = get_connection()
    c = conn.cursor()
    c.execute("UPDATE users SET last_daily = ?, daily_streak = ? WHERE user_id = ?", (now, streak, user_id))
    conn.commit()
    conn.close()

def get_daily_streak(user_id: int) -> int:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT daily_streak FROM users WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else 0

def can_claim_daily(user_id: int) -> Tuple[bool, Optional[str]]:
    data = get_user(user_id)
    last_daily = data["last_daily"]
    
    if not last_daily:
        return True, None
        
    last_date = datetime.datetime.fromisoformat(last_daily)
    now = datetime.datetime.now()
    delta = now - last_date
    
    if delta.total_seconds() < 86400: # 24 hours
        remaining = datetime.timedelta(seconds=86400) - delta
        hours, remainder = divmod(remaining.seconds, 3600)
        minutes, _ = divmod(remainder, 60)
        return False, f"{hours}h {minutes}m"
        
    return True, None

# --- Inventory Management ---

def add_item(user_id: int, item_name: str, quantity: int = 1):
    conn = get_connection()
    c = conn.cursor()
    
    # Check if item exists
    c.execute("SELECT quantity FROM inventory WHERE user_id = ? AND item_name = ?", (user_id, item_name))
    row = c.fetchone()
    
    if row:
        c.execute("UPDATE inventory SET quantity = quantity + ? WHERE user_id = ? AND item_name = ?", 
                  (quantity, user_id, item_name))
    else:
        c.execute("INSERT INTO inventory (user_id, item_name, quantity) VALUES (?, ?, ?)", 
                  (user_id, item_name, quantity))
        
    conn.commit()
    conn.close()

def remove_item(user_id: int, item_name: str, quantity: int = 1) -> bool:
    """Returns True if successful, False if not enough items."""
    conn = get_connection()
    c = conn.cursor()
    
    c.execute("SELECT quantity FROM inventory WHERE user_id = ? AND item_name = ?", (user_id, item_name))
    row = c.fetchone()
    
    if not row or row[0] < quantity:
        conn.close()
        return False
    
    new_qty = row[0] - quantity
    if new_qty <= 0:
        c.execute("DELETE FROM inventory WHERE user_id = ? AND item_name = ?", (user_id, item_name))
    else:
        c.execute("UPDATE inventory SET quantity = ? WHERE user_id = ? AND item_name = ?", (new_qty, user_id, item_name))
        
    conn.commit()
    conn.close()
    return True

def get_inventory(user_id: int) -> List[Tuple[str, int]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT item_name, quantity FROM inventory WHERE user_id = ?", (user_id,))
    items = c.fetchall()
    conn.close()
    return items

# --- Marriage Management ---

def set_partner(user_id_1: int, user_id_2: int, ring_name: str):
    now = datetime.datetime.now().isoformat()
    conn = get_connection()
    c = conn.cursor()
    
    # Update both users
    c.execute("UPDATE users SET partner_id = ?, marriage_date = ?, ring_used = ? WHERE user_id = ?", 
              (user_id_2, now, ring_name, user_id_1))
    c.execute("UPDATE users SET partner_id = ?, marriage_date = ?, ring_used = ? WHERE user_id = ?", 
              (user_id_1, now, ring_name, user_id_2))
              
    conn.commit()
    conn.close()

def divorce_user(user_id: int):
    conn = get_connection()
    c = conn.cursor()
    
    # Get partner ID first
    c.execute("SELECT partner_id FROM users WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    if row and row[0]:
        partner_id = row[0]
        # Clear for both
        c.execute("UPDATE users SET partner_id = NULL, marriage_date = NULL, ring_used = NULL WHERE user_id = ?", (user_id,))
        c.execute("UPDATE users SET partner_id = NULL, marriage_date = NULL, ring_used = NULL WHERE user_id = ?", (partner_id,))
        conn.commit()
        
    conn.close()
