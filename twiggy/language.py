"""Small deterministic Hinglish commands; free-form language stays with the model."""

import re


def is_hinglish(message: str) -> bool:
    return bool(re.search(
        r"[\u0900-\u097f]|\b(mujhe|chahiye|dikhao|dikha|karo|kuch|teekha|bhookh|haan|han|nahi|nahin|wala|wali|paise|rupaye|neeche|mein)\b",
        message, re.IGNORECASE,
    ))


def normalize_command(message: str) -> str:
    text = message.casefold().strip().rstrip(".!।?")
    exact = {
        "yes": "yes", "no": "no",
        "haan": "yes", "han": "yes", "ha": "yes", "हाँ": "yes", "हां": "yes",
        "haan confirm karo": "yes", "haan order confirm karo": "yes",
        "nahi": "no", "nahin": "no", "नहीं": "no",
        "cart dikhao": "cart", "mera cart dikhao": "cart", "कार्ट दिखाओ": "cart",
        "preview dikhao": "preview", "order review karo": "preview",
        "pehla add karo": "add the first one", "pehla wala add karo": "add the first one",
    }
    if text in exact:
        return exact[text]
    if match := re.fullmatch(r"(.+?)\s+(?:dikhao|dikha do)", text):
        # Reuse the English command parser. Constrained searches still go to
        # the model; never discard words describing allergies or budgets.
        return f"search {match[1]}"
    return message


def localize_reply(reply):
    result = reply.result or {}
    if result.get("status") in {"confirmation_required", "reconfirmation_required"}:
        again = "dobara " if result["status"] == "reconfirmation_required" else ""
        reply.message = (
            reply.message.split(". Reply ")[0]
            + f". Order place karne ke liye alag message mein {again}‘haan’ kahiye."
        )
    elif reply.tool in {"search_restaurants", "get_menu"}:
        if result.get("total_matches") == 0:
            reply.message = (
                "Aapke shehar, budget aur dietary preferences ke hisaab se "
                "matching dishes nahi mili. Koi aur dish search karein?"
            )
        elif reply.result:
            reply.message = "Yeh options mile hain:\n" + reply.message
    elif result.get("status") == "PLACED":
        reply.message = f"Order #{result['order_id']} place ho gaya! Orders mein track karein."
    elif reply.message == "Type ‘preview’ to review your cart before ordering.":
        reply.message = "Pehle ‘preview’ bhejkar cart review karein. Uske baad alag message mein ‘haan’ kahiye."
    elif reply.message == "Order not placed. Your cart is unchanged.":
        reply.message = "Order place nahi hua. Aapka cart wahi hai."
    elif reply.tool in {"view_cart", "add_to_cart"} and reply.result:
        reply.message = "Aapka cart:\n" + reply.message
    return reply
