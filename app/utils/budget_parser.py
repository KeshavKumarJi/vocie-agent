"""
Parse Hindi budget expressions into numeric INR values.
Examples: "40 se 60 lakh" → (4000000, 6000000)
          "ek crore" → (10000000, 10000000)
          "50 lakh" → (5000000, 5000000)
"""
import re
import logging

logger = logging.getLogger(__name__)

HINDI_NUMBERS = {
    "ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5,
    "chhe": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
    "bees": 20, "tees": 30, "chalis": 40, "pachas": 50,
    "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90,
}

MULTIPLIERS = {
    "lakh": 100_000,
    "lac": 100_000,
    "lakhs": 100_000,
    "crore": 10_000_000,
    "crores": 10_000_000,
    "karod": 10_000_000,
    "thousand": 1_000,
    "hazar": 1_000,
}

def _to_number(text: str) -> float:
    text = text.strip().lower()
    if text in HINDI_NUMBERS:
        return float(HINDI_NUMBERS[text])
    try:
        return float(text)
    except ValueError:
        return 0.0

def parse_budget(text: str) -> tuple:
    """Return (budget_min_inr, budget_max_inr)."""
    if not text:
        return None, None

    text_lower = text.lower()

    # Detect multiplier
    multiplier = 100_000  # default lakh
    for word, val in MULTIPLIERS.items():
        if word in text_lower:
            multiplier = val
            break

    # Find all numbers in the string (digits or Hindi words)
    numbers = []
    for word in re.split(r"[\s,-]+|\bse\b", text_lower):
        if word in HINDI_NUMBERS:
            numbers.append(HINDI_NUMBERS[word])
        else:
            try:
                numbers.append(float(re.sub(r"[^0-9.]", "", word)))
            except ValueError:
                pass

    numbers = [n for n in numbers if n > 0]

    if len(numbers) == 0:
        return None, None
    elif len(numbers) == 1:
        val = int(numbers[0] * multiplier)
        return val, val
    else:
        return int(min(numbers) * multiplier), int(max(numbers) * multiplier)
