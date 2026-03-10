import os
import json
import time
import html
import random
import requests

OUT_DIR = "quiz_data"
TARGET_PER_CATEGORY = 120
BATCH_SIZE = 50
API_URL = "https://opentdb.com/api.php"

# key -> config
CATEGORY_DEFS = {
    "Tech": {
        "name": "Tech",
        "opentdb_categories": [18],
    },

    # You can add more here later
}

def fetch_batch(amount: int, category_id: int):
    params = {
        "amount": amount,
        "type": "multiple",
        "category": category_id,
    }
    r = requests.get(API_URL, params=params, timeout=10)
    r.raise_for_status()
    data = r.json()
    return data.get("results", [])


def clean_question(raw: dict) -> dict:
    return {
        "question": html.unescape(raw["question"]),
        "correct_answer": html.unescape(raw["correct_answer"]),
        "incorrect_answers": [html.unescape(a) for a in raw["incorrect_answers"]],
        "category": raw.get("category", ""),
        "difficulty": raw.get("difficulty", ""),
    }


def build_category(key: str, cfg: dict):
    os.makedirs(OUT_DIR, exist_ok=True)
    target = TARGET_PER_CATEGORY
    collected: dict[str, dict] = {}

    print(f"\n=== Building category '{key}' ({cfg['name']}) ===")

    cat_ids = cfg["opentdb_categories"]
    attempts = 0
    max_attempts = 60  # safety

    while len(collected) < target and attempts < max_attempts:
        cat_id = random.choice(cat_ids)
        try:
            batch = fetch_batch(BATCH_SIZE, cat_id)
        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 429:
                print("  Rate limited. Cooling down...")
                time.sleep(8)
                attempts += 1
                continue
            else:
                raise

        for q in batch:
            text = html.unescape(q["question"])
            if text in collected:
                continue
            collected[text] = clean_question(q)
            if len(collected) >= target:
                break

        print(f"  Collected {len(collected)}/{target} for {cfg['name']}")
        attempts += 1
        time.sleep(2 + random.random())

    data_list = list(collected.values())
    out_path = os.path.join(OUT_DIR, f"{key}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data_list, f, ensure_ascii=False, indent=2)

    print(f"Saved {len(data_list)} questions to {out_path}")
    return data_list


def main():
    all_questions = []

    for key, cfg in CATEGORY_DEFS.items():
        data_list = build_category(key, cfg)
        all_questions.extend(data_list)

    # Build merged "all categories" file
    all_path = os.path.join(OUT_DIR, "all.json")
    with open(all_path, "w", encoding="utf-8") as f:
        json.dump(all_questions, f, ensure_ascii=False, indent=2)

    print(f"\nSaved {len(all_questions)} total questions to {all_path}")
    print("\nDone! You can now use these with your bot.")


if __name__ == "__main__":
    main()
