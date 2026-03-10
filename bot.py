import os 
import random
import asyncio
from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple, Optional

from dotenv import load_dotenv
load_dotenv()

import json
import discord
from discord import app_commands
from discord.ext import commands

# ================== CONFIG ==================
TOKEN = os.getenv("DISCORD_TOKEN")
WORD_LENGTH = 5
MAX_GUESSES = 6
WORDLIST_FILE = "wordle_words.json"
QUIZ_DATA_DIR = "quiz_data"
# ============================================

# ---------- WORDLE WORD LIST ----------

def load_word_list(path: str, length: int):
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    words = [w.lower() for w in raw if len(w) == length and w.isalpha()]
    if not words:
        raise RuntimeError("Word list empty or incompatible.")
    return words

WORD_LIST = load_word_list(WORDLIST_FILE, WORD_LENGTH)
WORD_SET = set(WORD_LIST)

# ---------- QUIZ DATA (CATEGORIES) ----------

# key: (label, filename)
CATEGORY_DEFS: Dict[str, Tuple[str, str]] = {
    "games": ("🎮 Games", "games.json"),
    "science": ("🔬 Science", "science.json"),
    "history": ("📜 History", "history.json"),
    "geography": ("🌍 Geography", "geography.json"),
    "animals": ("🐾 Animals & Nature", "animals.json"),
    "tech": ("💻 Tech", "tech.json"),
    "sports": ("🏀 Sports", "sports.json"),
    "anime": ("🎌 Anime", "anime.json"),
    "music": ("🎵 Music", "music.json"),
}

# Loaded questions per category key
QUIZ_POOLS: Dict[str, List[dict]] = {}


def load_quiz_pools():
    global QUIZ_POOLS
    if not os.path.isdir(QUIZ_DATA_DIR):
        raise RuntimeError(f"Quiz data directory '{QUIZ_DATA_DIR}' not found.")
    pools: Dict[str, List[dict]] = {}
    for key, (_, filename) in CATEGORY_DEFS.items():
        path = os.path.join(QUIZ_DATA_DIR, filename)
        if not os.path.isfile(path):
            print(f"[WARN] Quiz file missing for category '{key}': {path}")
            pools[key] = []
            continue
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise RuntimeError(f"Quiz file {path} must contain a list of questions.")
        cleaned = []
        for q in data:
            if (
                isinstance(q, dict)
                and "question" in q
                and "correct_answer" in q
                and "incorrect_answers" in q
                and isinstance(q["incorrect_answers"], list)
                and len(q["incorrect_answers"]) >= 3
            ):
                cleaned.append(q)
        if not cleaned:
            print(f"[WARN] No usable questions in {path}")
        pools[key] = cleaned

    # "all" category = union of all
    all_questions: List[dict] = []
    for key in CATEGORY_DEFS.keys():
        all_questions.extend(pools.get(key, []))
    if not all_questions:
        raise RuntimeError("No quiz questions found in any category.")
    pools["all"] = all_questions
    QUIZ_POOLS = pools


def get_category_label(key: str) -> str:
    if key == "all":
        return "🎲 All Categories"
    info = CATEGORY_DEFS.get(key)
    return info[0] if info else key


load_quiz_pools()

# ================== WORDLE LOGIC ==================

def score_guess(guess: str, answer: str) -> str:
    """
    Return a string of emoji squares: 🟩, 🟨, ⬛
    with proper duplicate handling.
    """
    guess = guess.lower()
    answer = answer.lower()
    result = ["⬛"] * len(guess)
    answer_chars = list(answer)

    # First pass: greens
    for i, (g, a) in enumerate(zip(guess, answer)):
        if g == a:
            result[i] = "🟩"
            answer_chars[i] = None  # mark as used

    # Second pass: yellows
    for i, g in enumerate(guess):
        if result[i] == "🟩":
            continue
        if g in answer_chars:
            result[i] = "🟨"
            answer_chars[answer_chars.index(g)] = None

    return "".join(result)


@dataclass
class WordleGame:
    answer: str
    max_guesses: int = MAX_GUESSES
    guesses_by_user: Dict[int, List[str]] = field(default_factory=dict)
    finished: bool = False
    winner_id: Optional[int] = None


# ================== QUIZ LOGIC (COMPETITIVE) ==================

@dataclass
class QuizQuestion:
    question: str
    options: List[str]
    correct_index: int
    category: str
    difficulty: str


@dataclass
class QuizGame:
    channel_id: int
    owner_id: int
    category_key: str
    current_question: Optional[QuizQuestion] = None
    scores: Dict[int, int] = field(default_factory=dict)
    players: List[int] = field(default_factory=list)
    total_questions: int = 10
    asked_questions: int = 0
    attempted_this_question: Set[int] = field(default_factory=set)
    # NEW: flag to prevent multiple "resolutions" of the same question
    question_closed: bool = False


LETTER_TO_INDEX = {"A": 0, "B": 1, "C": 2, "D": 3}


def make_quiz_question(category_key: str) -> QuizQuestion:
    pool = QUIZ_POOLS.get(category_key) or []
    if not pool:
        # fallback to "all" if this category is empty
        pool = QUIZ_POOLS.get("all") or []
        if not pool:
            raise RuntimeError("No questions available at all.")
    raw = random.choice(pool)
    correct = raw["correct_answer"]
    incorrect = raw["incorrect_answers"][:3]
    options = incorrect + [correct]
    random.shuffle(options)
    correct_index = options.index(correct)
    return QuizQuestion(
        question=raw["question"],
        options=options,
        correct_index=correct_index,
        category=raw.get("category", get_category_label(category_key)),
        difficulty=raw.get("difficulty", "unknown"),
    )


def format_quiz_leaderboard(game: QuizGame) -> str:
    if not game.scores:
        return "No points yet."
    sorted_scores = sorted(game.scores.items(), key=lambda x: x[1], reverse=True)
    lines = []
    for rank, (uid, pts) in enumerate(sorted_scores, start=1):
        lines.append(f"{rank}. <@{uid}> — **{pts}** pts")
    return "\n".join(lines)


# ================== BOT CLASS ==================

class WordleBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True  # needed to read quiz answers
        super().__init__(command_prefix="!", intents=intents)

        # Wordle
        self.games: Dict[Tuple[int, int], WordleGame] = {}
        self.scores: Dict[Tuple[int, int], Dict[int, int]] = {}

        # Quiz competitive per (guild, channel)
        self.quiz_competitive: Dict[Tuple[int, int], QuizGame] = {}

    async def setup_hook(self) -> None:
        # Initialize Database
        import database
        database.initialize_database()
        
        # Load Cogs
        await self.load_extension("cogs.economy")
        await self.load_extension("cogs.shop")
        await self.load_extension("cogs.marriage")
        await self.load_extension("cogs.fight")
        
        await self.tree.sync()

    async def on_ready(self):
        print(f"Logged in as {self.user} (ID: {self.user.id})")
        print("------")
        # Sync commands globally to ensure they appear
        # Note: Global sync can take up to an hour. For instant sync, use guild object.
        # But since we don't have the guild ID hardcoded, we'll strive for global sync.
        # However, to be safe, let's try to sync when ready as well.
        try:
            synced = await self.tree.sync()
            print(f"Synced {len(synced)} commands globally.")
        except Exception as e:
            print(f"Failed to sync: {e}")

    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return

        # handle quiz answers (A/B/C/D single word)
        await self.handle_quiz_answer(message)

        if message.content.strip().lower() == "i miss my wife" and message.author.id == 348734014426841098:
            if os.path.exists("wifeheh.gif"):
                await message.channel.send(file=discord.File("wifeheh.gif"))

        await self.process_commands(message)

    async def handle_quiz_answer(self, message: discord.Message):
        if message.guild is None:
            return

        content = message.content.strip()
        if not content or " " in content:
            return

        upper = content.upper()
        if upper not in LETTER_TO_INDEX:
            return

        guild_id = message.guild.id
        channel_id = message.channel.id
        user_id = message.author.id
        comp_key = (guild_id, channel_id)

        game = self.quiz_competitive.get(comp_key)
        if not game or not game.current_question:
            return

        # If this question is already resolved, ignore late answers
        if game.question_closed:
            return

        # user must be one of the joined players
        if user_id not in game.players:
            return

        # one attempt per question per user
        if user_id in game.attempted_this_question:
            return

        index = LETTER_TO_INDEX[upper]
        q = game.current_question

        if index >= len(q.options):
            return

        # mark that this player has tried
        game.attempted_this_question.add(user_id)

        # check correctness
        if index == q.correct_index:
            # guard against race: only FIRST correct answer is processed
            if game.question_closed:
                return
            game.question_closed = True

            # correct → +1 point, show scoreboard, next question
            game.scores[user_id] = game.scores.get(user_id, 0) + 1

            embed = discord.Embed(
                title="✅ Correct!",
                description=(
                    f"{message.author.mention} got it right.\n"
                    f"Answer: **{q.options[index]}**"
                ),
                colour=discord.Colour.green(),
            )
            embed.add_field(
                name="Leaderboard",
                value=format_quiz_leaderboard(game),
                inline=False,
            )
            await message.channel.send(embed=embed)

            # go to next question or end game (with small delay)
            await schedule_next_question_or_end(self, comp_key, message.channel)

        else:
            # wrong → public "your turn is over"
            remaining = len(game.players) - len(game.attempted_this_question)
            embed = discord.Embed(
                title="❌ Wrong",
                description=(
                    f"{message.author.mention}, your turn is over for this question.\n"
                    f"{remaining} player(s) can still answer."
                ),
                colour=discord.Colour.red(),
            )
            await message.channel.send(embed=embed)

            # if everyone tried and nobody got it → reveal & next
            if len(game.attempted_this_question) == len(game.players):
                # race guard: only one "no one got it" + next-question
                if game.question_closed:
                    return
                game.question_closed = True

                correct_answer = q.options[q.correct_index]
                reveal_embed = discord.Embed(
                    title="No one got it!",
                    description=f"The correct answer was: **{correct_answer}**",
                    colour=discord.Colour.orange(),
                )
                reveal_embed.add_field(
                    name="Leaderboard",
                    value=format_quiz_leaderboard(game),
                    inline=False,
                )
                await message.channel.send(embed=reveal_embed)

                await schedule_next_question_or_end(self, comp_key, message.channel)


bot = WordleBot()

# ---------- QUIZ HELPERS ----------

async def send_quiz_question_embed(
    bot: WordleBot,
    comp_key: Tuple[int, int],
    game: QuizGame,
    channel: discord.TextChannel,
):
    # if we've already asked all questions, end game
    if game.asked_questions >= game.total_questions:
        await end_quiz(bot, comp_key, channel, game)
        return

    # prepare next question
    game.current_question = make_quiz_question(game.category_key)
    game.attempted_this_question.clear()
    game.question_closed = False  # NEW: question is now open
    game.asked_questions += 1
    q = game.current_question

    options_text = "\n".join(
        f"{letter}) {opt}"
        for letter, opt in zip(["A", "B", "C", "D"], q.options[:4])
    )

    embed = discord.Embed(
        title=f"{get_category_label(game.category_key)} — Question {game.asked_questions}/{game.total_questions}",
        description=q.question,
        colour=discord.Colour.blurple(),
    )
    embed.add_field(name="Options", value=options_text, inline=False)
    embed.add_field(name="Category (source)", value=q.category, inline=True)
    embed.add_field(name="Difficulty", value=q.difficulty.title(), inline=True)
    embed.set_footer(text="Answer by sending A, B, C or D in the chat (single word).")

    await channel.send(embed=embed)

    # 60s timeout – if no one gets it right, reveal & next
    async def timeout_task():
        await asyncio.sleep(60)
        # check game still active and question unchanged
        stored = bot.quiz_competitive.get(comp_key)
        if not stored or stored is not game:
            return
        # if already closed by a correct answer or all-wrong, do nothing
        if stored.question_closed:
            return
        if stored.current_question is not q:
            return  # question already moved on

        stored.question_closed = True  # close the question due to timeout

        correct_answer = q.options[q.correct_index]
        timeout_embed = discord.Embed(
            title="⏰ Time's up!",
            description=f"No one answered in time.\nCorrect answer: **{correct_answer}**",
            colour=discord.Colour.orange(),
        )
        timeout_embed.add_field(
            name="Leaderboard",
            value=format_quiz_leaderboard(game),
            inline=False,
        )
        await channel.send(embed=timeout_embed)

        await schedule_next_question_or_end(bot, comp_key, channel)

    asyncio.create_task(timeout_task())


async def advance_quiz_or_end(
    bot: WordleBot,
    comp_key: Tuple[int, int],
    channel: discord.TextChannel,
):
    game = bot.quiz_competitive.get(comp_key)
    if not game:
        return

    if game.asked_questions >= game.total_questions:
        await end_quiz(bot, comp_key, channel, game)
    else:
        await send_quiz_question_embed(bot, comp_key, game, channel)


async def schedule_next_question_or_end(
    bot: WordleBot,
    comp_key: Tuple[int, int],
    channel: discord.TextChannel,
    delay: float = 3.0,
):
    """Temporarily clear the current question, announce the next-question delay,
    and schedule `advance_quiz_or_end` to run after `delay` seconds.
    """
    game = bot.quiz_competitive.get(comp_key)
    if not game:
        return

    # No active question during the delay → late answers are ignored
    game.current_question = None

    # Decide what message to show
    if game.asked_questions >= game.total_questions:
        msg = f"> Final results in {int(delay)} seconds…"
    else:
        msg = f"> Next question in {int(delay)} seconds…"

    await channel.send(msg)

    async def delayed():
        await asyncio.sleep(delay)
        await advance_quiz_or_end(bot, comp_key, channel)

    asyncio.create_task(delayed())


async def end_quiz(
    bot: WordleBot,
    comp_key: Tuple[int, int],
    channel: discord.TextChannel,
    game: QuizGame,
):
    embed = discord.Embed(
        title="🏁 Quiz Finished!",
        colour=discord.Colour.gold(),
    )
    embed.add_field(
        name="Final Leaderboard",
        value=format_quiz_leaderboard(game),
        inline=False,
    )
    await channel.send(embed=embed)
    # remove game
    bot.quiz_competitive.pop(comp_key, None)


# ---------- CATEGORY SELECT VIEW ----------

class CategorySelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label=get_category_label(key), value=key)
            for key in list(CATEGORY_DEFS.keys()) + ["all"]
        ]
        super().__init__(
            placeholder="Choose a category...",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction):
        view: CategorySelectView = self.view  # type: ignore
        if interaction.user.id != view.owner_id:
            await interaction.response.send_message(
                "Only the host who used /quiz_start can choose the category.",
                ephemeral=True,
            )
            return

        chosen_key = self.values[0]
        view.chosen_category = chosen_key

        # Switch this message into the lobby view (Join/Start)
        comp_key = (view.guild_id, view.channel_id)
        if comp_key in view.bot.quiz_competitive:
            await interaction.response.send_message(
                "A quiz is already running in this channel.",
                ephemeral=True,
            )
            return

        lobby_view = QuizLobbyView(
            bot=view.bot,
            guild_id=view.guild_id,
            channel_id=view.channel_id,
            owner_id=view.owner_id,
            total_questions=view.total_questions,
            category_key=chosen_key,
        )

        embed = discord.Embed(
            title="Quiz Lobby",
            description=(
                f"Category: **{get_category_label(chosen_key)}**\n\n"
                "Competitive quiz is starting!\n\n"
                "_No one yet – click **Join** to enter._"
            ),
            colour=discord.Colour.blue(),
        )
        embed.add_field(
            name="How it works",
            value=(
                "- Click **Join** to enter.\n"
                "- Host clicks **Start** to begin.\n"
                "- **One try per question.**\n"
                "- First correct answer gets the point.\n"
                "- Each question has **60 seconds**."
            ),
            inline=False,
        )

        await interaction.response.edit_message(embed=embed, view=lobby_view)


class CategorySelectView(discord.ui.View):
    def __init__(
        self,
        bot: WordleBot,
        guild_id: int,
        channel_id: int,
        owner_id: int,
        total_questions: int,
        timeout: Optional[float] = 120.0,
    ):
        super().__init__(timeout=timeout)
        self.bot = bot
        self.guild_id = guild_id
        self.channel_id = channel_id
        self.owner_id = owner_id
        self.total_questions = total_questions
        self.chosen_category: Optional[str] = None

        self.add_item(CategorySelect())


# ---------- LOBBY VIEW (JOIN + START) ----------

class QuizLobbyView(discord.ui.View):
    def __init__(
        self,
        bot: WordleBot,
        guild_id: int,
        channel_id: int,
        owner_id: int,
        total_questions: int,
        category_key: str,
        timeout: Optional[float] = 120.0,
    ):
        super().__init__(timeout=timeout)
        self.bot = bot
        self.guild_id = guild_id
        self.channel_id = channel_id
        self.owner_id = owner_id
        self.total_questions = total_questions
        self.category_key = category_key
        self.players: List[int] = []

    async def update_lobby_message(self, interaction: discord.Interaction):
        msg = interaction.message
        if not msg or not msg.embeds:
            return
        embed = msg.embeds[0]
        if self.players:
            names = "\n".join(f"<@{uid}>" for uid in self.players)
        else:
            names = "_No one yet – click **Join** to enter._"
        embed.description = (
            f"Category: **{get_category_label(self.category_key)}**\n\n"
            "**Players joined:**\n" + names
        )
        await msg.edit(embed=embed, view=self)

    @discord.ui.button(label="Join", style=discord.ButtonStyle.primary)
    async def join_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        if interaction.channel_id != self.channel_id:
            await interaction.response.send_message(
                "Use this in the original quiz channel.", ephemeral=True
            )
            return

        user_id = interaction.user.id
        if user_id in self.players:
            await interaction.response.send_message(
                "You already joined this quiz.", ephemeral=True
            )
            return

        self.players.append(user_id)
        await interaction.response.send_message(
            "You joined the quiz!", ephemeral=True
        )
        await self.update_lobby_message(interaction)

    @discord.ui.button(label="Start", style=discord.ButtonStyle.success)
    async def start_button(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button,
    ):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "Only the host can start the quiz.",
                ephemeral=True,
            )
            return

        if interaction.channel_id != self.channel_id:
            await interaction.response.send_message(
                "Use this in the original quiz channel.",
                ephemeral=True,
            )
            return

        if len(self.players) < 2:
            await interaction.response.send_message(
                "Need at least 2 players to start.",
                ephemeral=True,
            )
            return

        comp_key = (self.guild_id, self.channel_id)
        if comp_key in self.bot.quiz_competitive:
            await interaction.response.send_message(
                "A quiz is already running in this channel.",
                ephemeral=True,
            )
            return

        # create game
        game = QuizGame(
            channel_id=self.channel_id,
            owner_id=self.owner_id,
            category_key=self.category_key,
            total_questions=self.total_questions,
            players=self.players.copy(),
        )
        self.bot.quiz_competitive[comp_key] = game

        # disable buttons
        for child in self.children:
            child.disabled = True

        msg = interaction.message
        if msg and msg.embeds:
            embed = msg.embeds[0]
            embed.title = "Quiz Started!"
            embed.description = (
                f"Category: **{get_category_label(self.category_key)}**\n"
                "Players locked in.\n"
                "Answer by sending **A**, **B**, **C** or **D** in chat.\n\n"
                "Good luck!"
            )
            await msg.edit(embed=embed, view=self)

        await interaction.response.send_message(
            "Starting the quiz!", ephemeral=True
        )

        channel = interaction.channel
        if isinstance(channel, discord.TextChannel):
            await send_quiz_question_embed(self.bot, comp_key, game, channel)


# ================== WORDLE SLASH COMMANDS ==================

@bot.tree.command(name="wordle_start", description="Start a new Wordle game in this channel.")
@app_commands.describe(max_guesses="Number of guesses allowed (default 6)")
async def wordle_start(interaction: discord.Interaction, max_guesses: int = MAX_GUESSES):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Please use this command in a server channel, not in DMs.",
            ephemeral=True,
        )
        return

    key = (interaction.guild.id, interaction.channel_id)
    if key in bot.games and not bot.games[key].finished:
        await interaction.response.send_message(
            "A Wordle game is already running in this channel. Use /wordle_giveup to end it.",
            ephemeral=True,
        )
        return

    answer = random.choice(WORD_LIST)
    game = WordleGame(answer=answer, max_guesses=max_guesses)
    bot.games[key] = game

    bot.scores.setdefault(key, {})

    await interaction.response.send_message(
        f"New Wordle game started!\n"
        f"- Word length: **{WORD_LENGTH}**\n"
        f"- Max guesses: **{max_guesses}**\n\n"
        f"Use `/wordle_guess word:<your_guess>` to play.\n"
        f"Everyone in this channel shares the **same word**."
    )


@bot.tree.command(name="wordle_guess", description="Make a guess in the current Wordle game.")
@app_commands.describe(word="Your guess (must be a valid word)")
async def wordle_guess(interaction: discord.Interaction, word: str):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Please use this command in a server channel, not in DMs.",
            ephemeral=True,
        )
        return

    key = (interaction.guild.id, interaction.channel_id)
    game = bot.games.get(key)

    if not game:
        await interaction.response.send_message(
            "No active Wordle game in this channel. Start one with `/wordle_start`.",
            ephemeral=True,
        )
        return

    if game.finished:
        await interaction.response.send_message(
            "This round is already over. Start a new one with `/wordle_start`.",
            ephemeral=True,
        )
        return

    guess = word.lower().strip()

    if len(guess) != WORD_LENGTH:
        await interaction.response.send_message(
            f"Your guess must be exactly **{WORD_LENGTH}** letters.",
            ephemeral=True,
        )
        return

    if not guess.isalpha():
        await interaction.response.send_message(
            "Guess must contain letters only.",
            ephemeral=True,
        )
        return

    if guess not in WORD_SET:
        await interaction.response.send_message(
            "That word is not in the Wordle word list.",
            ephemeral=True,
        )
        return

    user_id = interaction.user.id
    user_guesses = game.guesses_by_user.setdefault(user_id, [])

    if len(user_guesses) >= game.max_guesses:
        await interaction.response.send_message(
            f"You've already used your **{game.max_guesses}** guesses this round.",
            ephemeral=True,
        )
        return

    user_guesses.append(guess)
    pattern = score_guess(guess, game.answer)

    if guess == game.answer:
        game.finished = True
        game.winner_id = user_id

        scores = bot.scores.setdefault(key, {})
        scores[user_id] = scores.get(user_id, 0) + 3

        await interaction.response.send_message(
            f"{interaction.user.mention} guessed it!\n"
            f"**{guess.upper()}**\n"
            f"{pattern}\n"
            f"Word was: **{game.answer.upper()}**\n\n"
            f"Use `/wordle_scores` to see the leaderboard, "
            f"or `/wordle_start` to play another round."
        )
        return

    remaining = game.max_guesses - len(user_guesses)

    if remaining <= 0:
        msg = (
            f"Your guess: **{guess.upper()}**\n"
            f"{pattern}\n"
            f"You've used all **{game.max_guesses}** guesses.\n"
            f"(Someone else can still solve it until the round ends.)"
        )
        await interaction.response.send_message(msg)
        return

    await interaction.response.send_message(
        f"Your guess: ||**{guess.upper()}**||\n"
        f"{pattern}\n"
        f"Guesses used: **{len(user_guesses)} / {game.max_guesses}**\n"
        f"Keep going!"
    )


@bot.tree.command(name="wordle_status", description="Check the current Wordle game status in this channel.")
async def wordle_status(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Please use this command in a server channel, not in DMs.",
            ephemeral=True,
        )
        return

    key = (interaction.guild.id, interaction.channel_id)
    game = bot.games.get(key)

    if not game:
        await interaction.response.send_message(
            "No active Wordle game in this channel.",
            ephemeral=True,
        )
        return

    if game.finished:
        winner = f"<@{game.winner_id}>" if game.winner_id else "N/A"
        await interaction.response.send_message(
            f"Current round is over.\n"
            f"Word was: **{game.answer.upper()}**\n"
            f"Winner: {winner}"
        )
        return

    lines = []
    for uid, guesses in game.guesses_by_user.items():
        lines.append(f"<@{uid}>: {len(guesses)} / {game.max_guesses} guesses used")

    if not lines:
        lines = ["No guesses yet. Be the first with `/wordle_guess`!"]

    await interaction.response.send_message(
        f"Word length: **{WORD_LENGTH}**\n"
        f"Max guesses: **{game.max_guesses}**\n"
        f"Status:\n" + "\n".join(lines)
    )


@bot.tree.command(name="wordle_giveup", description="End the current round and reveal the word.")
async def wordle_giveup(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Please use this command in a server channel, not in DMs.",
            ephemeral=True,
        )
        return

    key = (interaction.guild.id, interaction.channel_id)
    game = bot.games.get(key)

    if not game:
        await interaction.response.send_message(
            "No active Wordle game in this channel.",
            ephemeral=True,
        )
        return

    if game.finished:
        await interaction.response.send_message(
            f"The round is already over. The word was **{game.answer.upper()}**."
        )
        return

    game.finished = True
    await interaction.response.send_message(
        f"Round ended. The word was **{game.answer.upper()}**.\n"
        f"Start a fresh one with `/wordle_start`."
    )


@bot.tree.command(name="wordle_scores", description="Show the Wordle leaderboard for this channel.")
async def wordle_scores(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Please use this command in a server channel, not in DMs.",
            ephemeral=True,
        )
        return

    key = (interaction.guild.id, interaction.channel_id)
    scores = bot.scores.get(key, {})

    if not scores:
        await interaction.response.send_message(
            "No scores yet. Win a round to get on the leaderboard!"
        )
        return

    sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    lines = []
    for rank, (uid, pts) in enumerate(sorted_scores, start=1):
        lines.append(f"{rank}. <@{uid}> — **{pts}** pts")

    await interaction.response.send_message(
        "Wordle Leaderboard for this channel:\n" + "\n".join(lines)
    )


# ================== QUIZ SLASH COMMANDS (COMPETITIVE) ==================

@bot.tree.command(name="quiz_start", description="Start a competitive quiz (category + join button).")
@app_commands.describe(questions="Number of questions to play (default 15)")
async def quiz_start(interaction: discord.Interaction, questions: int = 15):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Use this in a server channel.",
            ephemeral=True,
        )
        return

    guild_id = interaction.guild.id
    channel_id = interaction.channel_id
    comp_key = (guild_id, channel_id)

    if comp_key in bot.quiz_competitive:
        await interaction.response.send_message(
            "A quiz is already running in this channel.",
            ephemeral=True,
        )
        return

    questions = max(1, min(50, questions))  # clamp
    owner_id = interaction.user.id

    view = CategorySelectView(
        bot=bot,
        guild_id=guild_id,
        channel_id=channel_id,
        owner_id=owner_id,
        total_questions=questions,
    )

    embed = discord.Embed(
        title="Choose Quiz Category",
        description="Select a category from the dropdown below to set up your competitive quiz.",
        colour=discord.Colour.blue(),
    )
    await interaction.response.send_message(embed=embed, view=view)


@bot.tree.command(name="quiz_stop", description="Stop the competitive quiz in this channel.")
async def quiz_stop(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Use this in a server channel.",
            ephemeral=True,
        )
        return

    comp_key = (interaction.guild.id, interaction.channel_id)
    game = bot.quiz_competitive.pop(comp_key, None)
    if not game:
        await interaction.response.send_message(
            "No quiz is running in this channel.",
            ephemeral=True,
        )
    else:
        await interaction.response.send_message("Quiz stopped.")


@bot.tree.command(name="quiz_scores", description="Show current quiz scores for this channel.")
async def quiz_scores(interaction: discord.Interaction):
    if interaction.guild is None:
        await interaction.response.send_message(
            "Use this in a server channel.",
            ephemeral=True,
        )
        return

    comp_key = (interaction.guild.id, interaction.channel_id)
    game = bot.quiz_competitive.get(comp_key)
    if not game:
        await interaction.response.send_message("No quiz running here.")
        return

    embed = discord.Embed(
        title=f"📊 Quiz Leaderboard — {get_category_label(game.category_key)}",
        colour=discord.Colour.gold(),
    )
    embed.add_field(
        name="Players",
        value=format_quiz_leaderboard(game),
        inline=False,
    )
    await interaction.response.send_message(embed=embed)


# ================== RUN BOT ==================
if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError("Please set your bot token in the .env file as DISCORD_TOKEN.")
    bot.run(TOKEN)
