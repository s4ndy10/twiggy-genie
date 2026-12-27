from typing import Annotated, Literal, Self

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from twiggy.auth import CurrentUser, Database, Token, issue_token
from twiggy.models import Cart, User

router = APIRouter(prefix="/api", tags=["Profiles"])

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
City = Annotated[str, Field(min_length=1, max_length=100)]
Budget = Annotated[int, Field(strict=True, gt=0, le=2_147_483_647)]
Allergens = list[Annotated[str, Field(min_length=1, max_length=80)]]

ALIASES = {
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree_nuts": "tree_nut",
    "eggs": "egg",
    "milk": "dairy",
    "paneer": "dairy",
    "cheese": "dairy",
    "butter": "dairy",
    "ghee": "dairy",
    "cream": "dairy",
    "curd": "dairy",
    "yogurt": "dairy",
    "yoghurt": "dairy",
    "whey": "dairy",
    "lactose": "dairy",
    "soya": "soy",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
}


def normalize_allergens(values: list[str]) -> list[str]:
    result = set()
    for value in values:
        name = "_".join(value.lower().replace("-", " ").split())
        if not name:
            raise ValueError("Empty allergen")
        if name in {"nut", "nuts"}:
            result.update(("peanut", "tree_nut"))
        else:
            result.add(ALIASES.get(name, name))
    return sorted(result)


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    city: City | None = None
    diet: Diet | None = None
    allergens: Allergens = Field(default_factory=list)
    budget: Budget = 500
    address: str | None = Field(default=None, min_length=1, max_length=500)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("allergens")
    @classmethod
    def canonical_allergens(cls, values: list[str]) -> list[str]:
        return normalize_allergens(values)

    @model_validator(mode="after")
    def paired_coordinates(self) -> Self:
        supplied = self.model_fields_set & {"lat", "lng"}
        if len(supplied) == 1 or (self.lat is None) != (self.lng is None):
            raise ValueError("Provide both lat and lng")
        return self


class EvalProfile(ProfileUpdate):
    city: City
    diet: Diet


@router.post("/eval/token")
def evaluation_token(profile: EvalProfile, db: Database) -> Token:
    user = User(**profile.model_dump())
    db.add(user)
    db.flush()
    return issue_token(db, user.id)


@router.get("/profile", response_model=ProfileUpdate)
def get_profile(user: CurrentUser) -> User:
    return user


@router.patch("/profile", response_model=ProfileUpdate)
def update_profile(profile: ProfileUpdate, user: CurrentUser, db: Database) -> User:
    db.refresh(user, with_for_update=True)
    changes = profile.model_dump(exclude_unset=True)
    if any(changes[key] is None for key in ("city", "diet") if key in changes):
        raise HTTPException(422, "City and diet cannot be cleared")
    if "city" in changes and changes["city"] != user.city:
        changes.setdefault("address", None)
    if "address" in changes and "lat" not in changes:
        changes.update(lat=None, lng=None)
    for key, value in changes.items():
        setattr(user, key, value)
    cart = db.get(Cart, user.id)
    if cart and changes:
        cart.version += 1
    db.commit()
    return user
