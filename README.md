# LexiBot - The Ultimate Discord Companion

> *Engage your Discord community with a seamless multiplayer Wordle experience.*
> *Challenge your friends to fast-paced, real-time trivia quizzes across various categories.*
> *Build a thriving server economy with virtual currency, shops, and interactive mini-games.*
> *Foster social interaction through fun economy commands and competitive leaderboards.*

LexiBot is a multi-purpose Discord bot designed to bring engaging games, trivia, and a full-fledged economy system to your server. 

## Features
- **Wordle:** Play a collaborative, channel-wide game of Wordle.
- **Trivia Quiz:** Competitive multiplayer trivia with multiple categories.
- **Economy:** Earn coins, shop for roles, get married, and fight other users!
- **Persistent Data:** Stores user balances, items, and relationships in a local SQLite database.

## Screenshots
*(Add screenshots of your bot in action here!)*

<!-- Placeholder for Screenshot 1: Bot Profile or Wordle Gameplay -->
![Wordle Gameplay](https://via.placeholder.com/600x300?text=Wordle+Gameplay+Screenshot)

<!-- Placeholder for Screenshot 2: Trivia Quiz -->
![Trivia Quiz](https://via.placeholder.com/600x300?text=Trivia+Quiz+Screenshot)

<!-- Placeholder for Screenshot 3: Economy Shop -->
![Economy Shop](https://via.placeholder.com/600x300?text=Economy+Shop+Screenshot)

## Setup & Run

1. **Clone the repository:**
   ```bash
   git clone <your-repo-link>
   cd wordlebot
   ```
2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
   *(Note: ensure you have `discord.py` and `python-dotenv` installed)*
   
3. **Set up your environment variables:**
   Create a `.env` file in the root directory and add your bot token:
   ```env
   DISCORD_TOKEN=your_bot_token_here
   ```
   
4. **Run the bot:**
   ```bash
   python bot.py
   ```
