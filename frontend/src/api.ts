export type Profile = {
  city: string;
  diet: string;
  allergens: string[];
  budget: number;
  address?: string;
};
export type Item = {
  dish_id: string;
  name: string;
  quantity: number;
  subtotal: number;
};
export type Cart = {
  items: Item[];
  total: number;
  restaurant_name: string;
  eta_minutes: number;
  issue?: string;
};
export type Order = {
  order_id: number;
  items: Item[];
  total: number;
  status: string;
  can_cancel: boolean;
};
export type Menu = {
  name: string;
  is_open: boolean;
  dishes: { id: string; name: string; price: number; eta_minutes: number }[];
};
export type Turn = {
  query: string;
  message: string;
  tool?: string;
  ok?: boolean;
  menus?: Menu[];
  approval?: boolean;
};

let token = sessionStorage.getItem("twiggy");
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const res = await fetch("/api/" + path, {
    method,
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + token,
    },
    body: JSON.stringify(body),
  });
  if (res.status === 401) {
    sessionStorage.removeItem("twiggy");
    throw Error("Session expired. Reload to start again.");
  }
  if (!res.ok) {
    const detail = (await res.json()).detail;
    throw Error(
      typeof detail === "string"
        ? detail
        : "Please check your details and try again.",
    );
  }
  return res.json();
}

export async function start() {
  if (!token) {
    token = (
      await api<{ token: string }>("eval/token", "POST", {
        city: "Bengaluru",
        diet: "veg",
        budget: 500,
        allergens: [],
      })
    ).token;
    sessionStorage.setItem("twiggy", token);
  }
  return api<Profile>("profile");
}

export async function chat(message: string, update: (turn: Turn) => void) {
  const res = await fetch("/api/genie/chat", {
    method: "POST",
    headers: {
      Accept: "text/event-stream",
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ message }),
  });
  if (!res.ok || !res.body) throw Error("Could not start chat. Please reload.");
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  const turn: Turn = { query: message, message: "" };
  while (true) {
    const { done, value } = await reader.read();
    if (done)
      throw Error(
        "Chat interrupted. Check your cart and orders before retrying.",
      );
    buffer += value;
    const events = buffer.split("\n\n");
    buffer = events.pop()!;
    for (const event of events) {
      if (!event.startsWith("event: ")) continue;
      const [kind, payload] = event.slice(7).split("\ndata: ");
      const data = JSON.parse(payload);
      if (kind === "error") throw Error(data);
      if (kind === "tool") turn.tool = data.name;
      if (kind === "tool_end") turn.ok = data.ok;
      if (kind === "text") turn.message += data;
      if (kind === "done") {
        if (data.result && data.tool === "search_restaurants")
          turn.menus = data.result.restaurants;
        if (data.result && data.tool === "get_menu") turn.menus = [data.result];
        turn.approval = [
          "confirmation_required",
          "reconfirmation_required",
        ].includes(data.result?.status);
        update({ ...turn });
        return;
      }
      update({ ...turn });
    }
  }
}
