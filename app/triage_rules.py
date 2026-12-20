import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Category = Literal["account", "backend", "frontend", "other"]
Priority = Literal["low", "medium", "high"]
CardId = Literal["C-ACCOUNT", "C-BACKEND", "C-FRONTEND", "C-OTHER"]

CARD_IDS: tuple[CardId, ...] = ("C-ACCOUNT", "C-BACKEND", "C-FRONTEND", "C-OTHER")
CARD_FILE = Path(__file__).resolve().parents[1] / "data" / "category_cards.json"
WORD = re.compile(r"[^\W_]+", re.UNICODE)

ACCESS_BREACH = re.compile(
    r"чуж\w*\s+(?:приватн\w*\s+)?(?:заявк|запис|дан)|"
    r"порушення\s+(?:контролю\s+)?(?:прав\s+)?доступ|"
    r"без\s+дозволу\s+(?:бач|отрим|відкрив)"
)
DATA_LOSS = re.compile(
    r"(?:втрат\w*|втрач\w*|зник\w*|видален\w*)\s+(?:збережен\w*\s+)?(?:дан|запис|заяв|коментар)|"
    r"(?:дані|записи|заявки|коментарі)\s+(?:втрачен|зник|видален)"
)
EVERYONE = re.compile(r"\b(?:усі\w*|всі\w*|всіх|усіх|жоден)\b")
BLOCKED = re.compile(r"не (?:мож|прац|відкрив|зберіга|завантаж|створ)|недоступ|зупини|неможлив|заблок")
NO_WORKAROUND = re.compile(
    r"обхідн\w*\s+шлях\w*\s+немає|немає\s+(?:обхідн|альтернатив|інш\w*\s+способ)|"
    r"без обхідн|інш\w*\s+способ\w*\s+немає"
)
LOW_IMPACT = re.compile(
    r"косметич|опечат|друкарськ|орфограф|піксел|відрізня\w*\s+від\s+макет|"
    r"(?:усі|всі)\s+(?:дії|функції)\s+прац|збоїв\s+немає|"
    r"просимо\s+додати|побажан|за\s+бажанням"
)


class Suggestion(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)

    category: Category
    priority: Priority
    summary: str = Field(min_length=1, max_length=160)


@dataclass(frozen=True)
class Card:
    id: CardId
    category: Category
    text: str
    keywords: tuple[str, ...]


def load_cards(path: Path = CARD_FILE) -> dict[CardId, Card]:
    records = json.loads(path.read_text(encoding="utf-8"))
    cards = {
        record["id"]: Card(
            record["id"], record["category"], record["text"], tuple(record["keywords"])
        )
        for record in records
    }
    if set(cards) != set(CARD_IDS) or len(records) != len(CARD_IDS):
        raise ValueError("Expected exactly the four triage category cards")
    return cards


def select_cards(title: str, description: str, cards: dict[CardId, Card]) -> tuple[Card, ...]:
    words = WORD.findall(f"{title} {description}".casefold())

    def score(card_id: CardId) -> int:
        matches = 0
        for keyword in cards[card_id].keywords:
            parts = keyword.split()
            for index in range(len(words) - len(parts) + 1):
                matches += all(
                    word.startswith(prefix) for word, prefix in zip(words[index:], parts)
                )
        return matches

    scored = [(card_id, score(card_id)) for card_id in CARD_IDS]
    ranked = sorted(scored, key=lambda pair: pair[1], reverse=True)
    return tuple(cards[card_id] for card_id, points in ranked[:2] if points) or (cards["C-OTHER"],)


class RuleBasedClassifier:
    def __init__(self, cards: dict[CardId, Card]) -> None:
        self.cards = cards

    def classify(self, title: str, description: str) -> Suggestion:
        evidence = description.casefold()
        affected = f"{title} {description}".casefold()
        breach = bool(ACCESS_BREACH.search(affected))
        category = "account" if breach else select_cards(title, description, self.cards)[0].category
        priority: Priority = "medium"
        if breach or DATA_LOSS.search(evidence) or (
            EVERYONE.search(evidence) and BLOCKED.search(evidence) and NO_WORKAROUND.search(evidence)
        ):
            priority = "high"
        elif LOW_IMPACT.search(evidence):
            priority = "low"

        summary = " ".join((description.strip() or title.strip()).split())
        if len(summary) > 160:
            summary = summary[:159].rsplit(" ", 1)[0].rstrip(",;:") + "…"
        return Suggestion(category=category, priority=priority, summary=summary or "Опис відсутній.")
