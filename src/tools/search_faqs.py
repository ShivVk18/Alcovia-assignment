import math
import re

from src.services.data_service import DataService
from src.utils.responses import error_response
from src.utils.validation import is_non_empty_string

MAX_RESULTS = 5

# An FAQ must cover more than this share of the query's meaning to be returned
MIN_COVERAGE = 0.5

# Words that say nothing about the topic, including how people refer to a child or a day
STOPWORDS = set(
    "a about after all an and any are as at back be before by can could do does did during for "
    "from get give gets has have hello hi how i if in into is it know many may me much must my "
    "need next of on or our please should so tell that the their them there they this to us want "
    "was we what when where which while who will with would you your "
    "son daughter kid child children end fee fees rule rules time timing timings "
    "monday tuesday wednesday thursday friday saturday sunday today tomorrow".split()
)

# Everyday words mapped to the words the FAQs use
SYNONYMS = {
    "money": "refund", "reimbursement": "refund",
    "move": "reschedule", "postpone": "reschedule", "shift": "reschedule",
    "switch": "change",
    "pay": "payment", "installments": "instalments",
    "brother": "sibling", "sister": "sibling",
    "touch": "contact", "reach": "contact",
    "holiday": "break", "holidays": "break", "vacation": "break",
    "duration": "long", "length": "long",
    "college": "university", "see": "visible", "private": "protected", "privacy": "protected",
}


def stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s", "e"):
        if word.endswith(suffix) and not word.endswith("ss") and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {
        stem(SYNONYMS.get(word, word))
        for word in words
        if len(word) > 1 and word not in STOPWORDS and not word.isdigit()
    }


def visible_faqs(role: str, data_service: DataService) -> list[dict]:
    """FAQs this role may see, keeping only the newest version of each question."""
    latest = {}
    for faq in data_service.faqs:
        # "internal" entries are for staff, so only coaches get them
        if faq["audience"] != "all" and role != "coach":
            continue
        key = faq["question"].strip().lower()
        if key not in latest or faq["updated_at"] > latest[key]["updated_at"]:
            latest[key] = faq
    return list(latest.values())


def search_faqs(query: str, role: str, data_service: DataService) -> dict:
    if not is_non_empty_string(query):
        return error_response("invalid_request", "query must be a non-empty string.")

    faqs = visible_faqs(role, data_service)
    question_tokens = [tokenize(f["question"]) for f in faqs]
    answer_tokens = [tokenize(f["answer"]) for f in faqs]

    scores = [0.0] * len(faqs)
    covered = [0.0] * len(faqs)
    total = 0.0
    for token in tokenize(query):
        matches = [i for i in range(len(faqs)) if token in question_tokens[i] | answer_tokens[i]]
        # Rare words count more. A word no FAQ contains counts most: it is
        # evidence that the FAQs do not answer this query.
        rarity = math.log(1 + len(faqs) / max(len(matches), 0.5))
        total += rarity
        for i in matches:
            covered[i] += rarity
            scores[i] += rarity * (3 if token in question_tokens[i] else 1)

    ranked = sorted(
        (i for i in range(len(faqs)) if covered[i] > MIN_COVERAGE * total),
        key=lambda i: -scores[i],
    )
    return {
        "results": [
            {
                key: faqs[i][key]
                for key in ("faq_id", "question", "answer", "updated_at")
            }
            for i in ranked[:MAX_RESULTS]
        ]
    }
