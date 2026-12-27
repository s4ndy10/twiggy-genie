"""Time-of-day recommendations from the same profile-filtered catalogue."""

from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter

from twiggy.auth import CurrentUser, Database
from twiggy.catalogue import Filters, search_restaurants

router = APIRouter(prefix="/api/suggestions", tags=["Suggestions"])


def time_context(now: datetime):
    hour = now.astimezone(ZoneInfo("Asia/Kolkata")).hour
    if 5 <= hour < 11:
        return "Breakfast", "South Indian"
    if 11 <= hour < 16:
        return "Lunch", "North Indian"
    if 16 <= hour < 19:
        return "Evening snacks", "Street Food"
    if 19 <= hour < 23:
        return "Dinner", "Biryani"
    return "Late-night bites", "Healthy"


@router.get("")
def suggestions(user: CurrentUser, db: Database):
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    label, cuisine = time_context(now)
    menus = search_restaurants(user, db, Filters(cuisine=cuisine))
    fallback = not menus
    if fallback:
        menus = search_restaurants(user, db, Filters())
    picks = [
        {"restaurant": menu.name, "dish": menu.dishes[0]}
        for menu in menus[:3]
    ]
    return {
        "label": label, "local_time": now.strftime("%H:%M"), "timezone": "Asia/Kolkata",
        "city": user.city,
        "reason": (
            f"No eligible {cuisine} options right now; here are other matching dishes."
            if fallback else f"{cuisine} picks for {label.lower()}, filtered by your profile."
        ),
        "picks": picks,
    }
