import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Sparkles,
  MapPin,
  ChevronDown,
  ShoppingBag,
  ReceiptText,
  ArrowUp,
  ArrowUpRight,
  Clock3,
  IndianRupee,
  Salad,
  SlidersHorizontal,
  Plus,
  Minus,
  X,
  Leaf,
  Wallet,
  ShieldCheck,
  Terminal,
  Check,
  LoaderCircle,
  Trash2,
  ShoppingBasket,
} from "lucide-react";
import "@fontsource-variable/dm-sans";
import "@fontsource-variable/bricolage-grotesque";
import "./style.css";
import {
  api,
  start,
  chat,
  type Cart,
  type Turn,
  type Profile,
  type Order,
} from "./api";

const diets: Record<string, string> = {
  veg: "Vegetarian",
  nonveg: "Non-vegetarian",
  eggetarian: "Eggetarian",
  jain: "Jain",
};
const shortcuts = [
  ["dosa", "Masala dosa"],
  ["biryani", "Biryani"],
  ["paneer", "Paneer tikka"],
];
const prompts = [
  {
    icon: IndianRupee,
    label: "Meals under ₹300",
    query: "Show me meals under ₹300",
  },
  {
    icon: Clock3,
    label: "Under 30 min",
    query: "Find food delivered within 30 minutes",
  },
  {
    icon: Salad,
    label: "Something healthy",
    query: "Find me something healthy",
  },
];
const toolNames: Record<string, string> = {
  search_restaurants: "Search restaurants",
  get_menu: "Read menu",
  add_to_cart: "Update cart",
  preview_order: "Preview order",
  place_order: "Place order",
  view_cart: "Read cart",
  cancel_order: "Cancel order",
  track_order: "Track order",
};

function App() {
  const [profile, setProfile] = useState<Profile>();
  const [cart, setCart] = useState<Cart>();
  const [orders, setOrders] = useState<Order[]>([]);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [modal, setModal] = useState("");
  const log = useRef<HTMLDivElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const locked = busy || !profile;
  const count = cart?.items.reduce((n, item) => n + item.quantity, 0) || 0;
  async function refresh() {
    setCart(await api<Cart>("cart"));
  }
  useEffect(() => {
    start()
      .then(setProfile)
      .then(refresh)
      .catch((e) => setError(e.message));
  }, []);
  useEffect(() => {
    if (modal) dialog.current?.showModal();
    else dialog.current?.close();
  }, [modal]);
  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [turns]);

  async function send(value: string) {
    const query = value.trim();
    if (!query || locked) return;
    setBusy(true);
    setModal("");
    setError("");
    setInput("");
    setTurns((t) => [...t, { query, message: "" }]);
    try {
      await chat(query, (turn) => setTurns((t) => [...t.slice(0, -1), turn]));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      await refresh().catch((e) => setError(e.message));
      setBusy(false);
    }
  }
  async function showOrders() {
    try {
      setOrders(await api<Order[]>("orders"));
      setModal("My orders");
    } catch (e) {
      setError((e as Error).message);
    }
  }
  async function save(form: HTMLFormElement) {
    const values = Object.fromEntries(new FormData(form));
    try {
      const next = await api<Profile>("profile", "PATCH", {
        ...values,
        budget: Number(values.budget),
        address: values.address || null,
        allergens: String(values.allergens)
          .split(",")
          .map((x) => x.trim())
          .filter(Boolean),
      });
      setProfile(next);
      setModal("");
      setError("");
      setTurns([]);
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    }
  }
  const preferences = () => setModal("Preferences");
  const basket = (
    <section className="basket box">
      <h2>
        <ShoppingBag />
        Your cart <span className="badge">{count}</span>
      </h2>
      {!cart?.items.length ? (
        <div className="empty">
          <div className="basketIcon">
            <ShoppingBasket size={52} strokeWidth={1.5} />
            <Sparkles size={21} />
          </div>
          <h3>Your cart is empty</h3>
          <p>
            Ask Genie to find something
            <br />
            delicious to get started.
          </p>
        </div>
      ) : (
        <>
          <strong>{cart.restaurant_name}</strong>
          {cart.items.map((i) => (
            <div key={i.dish_id} className="line">
              <div>
                {i.name}
                <div className="stepper">
                  <button
                    aria-label={"Decrease " + i.name}
                    disabled={locked}
                    onClick={() =>
                      send(
                        i.quantity === 1
                          ? `remove ${i.dish_id}`
                          : `set ${i.dish_id} ${i.quantity - 1}`,
                      )
                    }
                  >
                    {i.quantity === 1 ? <Trash2 /> : <Minus />}
                  </button>
                  {i.quantity}
                  <button
                    aria-label={"Increase " + i.name}
                    disabled={locked}
                    onClick={() => send(`set ${i.dish_id} ${i.quantity + 1}`)}
                  >
                    <Plus />
                  </button>
                </div>
              </div>
              <b>₹{i.subtotal}</b>
            </div>
          ))}
          <div className="line">
            <b>Total</b>
            <b>₹{cart.total}</b>
          </div>
          <p>{cart.issue || `Estimated delivery · ${cart.eta_minutes} min`}</p>
        </>
      )}
      <button
        className="primary"
        disabled={locked || !count || !!cart?.issue}
        onClick={() => send("preview")}
      >
        Review order <ArrowUpRight size={18} />
      </button>
    </section>
  );

  return (
    <>
      <header>
        <nav>
          <div className="brand">
            <span>
              <Sparkles size={25} />
            </span>
            Twiggy <em>Genie</em>
          </div>
          <button className="city" disabled={locked} onClick={preferences}>
            <MapPin size={18} />
            {profile?.city || "Bengaluru"}
            <ChevronDown size={15} />
          </button>
          <button
            className="orders"
            aria-label="My orders"
            disabled={locked}
            onClick={showOrders}
          >
            <ReceiptText size={19} />
            <span>My orders</span>
          </button>
          <button
            className="mobile"
            aria-label="Your cart"
            onClick={() => setModal("Cart")}
          >
            <ShoppingBag size={20} />
            {count}
          </button>
          <button
            className="avatar"
            disabled={locked}
            onClick={preferences}
            aria-label="Preferences"
          >
            <SlidersHorizontal size={20} />
          </button>
        </nav>
      </header>
      <main>
        <section className="box chat">
          <div className="chatTitle">
            <h2>
              <Sparkles />
              Genie chat
            </h2>
            <span className="status">
              <i /> {busy ? "Thinking…" : profile ? "Online" : "Connecting"}
            </span>
          </div>
          <div className="scroll" ref={log}>
            {!turns.length ? (
              <div className="welcome">
                <div className="hero">
                  <div>
                    <strong>Hi, I’m Genie!</strong>
                    <h1>
                      What are you
                      <br />
                      craving today?
                    </h1>
                    <p>I’ll find it, add it, and help you order.</p>
                  </div>
                  <img src="/genie.svg" alt="" />
                </div>
                <h3>Explore favourites</h3>
                <div className="cards">
                  {shortcuts.map(([id, title]) => (
                    <button
                      key={id}
                      disabled={locked}
                      onClick={() => send("search " + title)}
                    >
                      <img src={`/${id}.webp`} alt="" />
                      <span>
                        {title}
                        <ArrowUpRight size={17} />
                      </span>
                    </button>
                  ))}
                </div>
                <div className="prompts">
                  {prompts.map(({ icon: Icon, label, query }) => (
                    <button
                      key={label}
                      disabled={locked}
                      onClick={() => send(query)}
                    >
                      <Icon size={16} />
                      {label}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              turns.map((turn, index) => {
                const current = index === turns.length - 1;
                const results = turn.menus?.flatMap((menu) =>
                  menu.dishes.map((d) => ({
                    ...d,
                    restaurant: menu.name,
                    open: menu.is_open,
                  })),
                );
                return (
                  <article key={index}>
                    <div className="query">{turn.query}</div>
                    {turn.tool && (
                      <div className="trace" title={turn.tool}>
                        <Terminal size={15} />
                        {toolNames[turn.tool]} <code>{turn.tool}</code>
                        {turn.ok === undefined ? (
                          <LoaderCircle className="spin" />
                        ) : turn.ok ? (
                          <Check />
                        ) : (
                          <X />
                        )}
                      </div>
                    )}
                    {results?.length ? (
                      <div className="results">
                        {results.map((d) => (
                          <div key={d.id} className="line">
                            <div>
                              <b>
                                {d.name} · ₹{d.price}
                              </b>
                              <p>
                                {d.restaurant} · {d.eta_minutes} min · {d.id}
                              </p>
                            </div>
                            <button
                              disabled={locked || !d.open}
                              onClick={() => send(`add ${d.id}`)}
                            >
                              {d.open ? "Add +" : "Closed"}
                            </button>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="answer">
                        {turn.message || (current && busy ? "Thinking…" : "")}
                      </div>
                    )}
                    {turn.approval && current && (
                      <div className="approval">
                        <button
                          className="primary"
                          disabled={locked}
                          onClick={() => send("yes")}
                        >
                          Yes, confirm order
                        </button>
                        <button disabled={locked} onClick={() => send("no")}>
                          No, go back
                        </button>
                      </div>
                    )}
                  </article>
                );
              })
            )}
          </div>
          <div className="bottom">
            {error && <p role="alert">{error}</p>}
            <form
              className="composer"
              onSubmit={(e) => {
                e.preventDefault();
                send(input);
              }}
            >
              <input
                maxLength={1500}
                aria-label="Message Genie"
                placeholder="Ask Genie for a dish, cuisine or craving…"
                value={input}
                onChange={(e) => setInput(e.target.value)}
              />
              <button
                className="send"
                aria-label="Send"
                disabled={locked || !input.trim()}
              >
                <ArrowUp />
              </button>
            </form>
            <small>
              <ShieldCheck size={15} />
              Genie always asks before placing an order.
            </small>
          </div>
        </section>
        <aside>
          {basket}
          <section className="box prefs">
            <h2>
              Preferences
              <button disabled={locked} onClick={preferences}>
                Edit
              </button>
            </h2>
            <p>
              <Leaf />
              Diet<b>{diets[profile?.diet || "veg"]}</b>
            </p>
            <p>
              <Wallet />
              Budget<b>₹{profile?.budget || 500}</b>
            </p>
            <p>
              <ShieldCheck />
              Allergens<b>{profile?.allergens.join(", ") || "None"}</b>
            </p>
          </section>
        </aside>
      </main>
      <dialog ref={dialog} onClose={() => setModal("")}>
        <button
          className="close"
          aria-label="Close"
          onClick={() => setModal("")}
        >
          <X />
        </button>
        {modal === "Cart" ? basket : <h2>{modal}</h2>}
        {modal === "Preferences" && profile && (
          <form
            className="edit"
            onSubmit={(e) => {
              e.preventDefault();
              save(e.currentTarget);
            }}
          >
            <label>
              City
              <select name="city" defaultValue={profile.city}>
                {[
                  "Bengaluru",
                  "Mumbai",
                  "Delhi",
                  "Hyderabad",
                  "Chennai",
                  "Pune",
                ].map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </label>
            <label>
              Delivery address
              <input
                name="address"
                defaultValue={profile.address || ""}
                placeholder="Optional"
              />
            </label>
            <label>
              Diet
              <select name="diet" defaultValue={profile.diet}>
                {Object.entries(diets).map(([key, name]) => (
                  <option key={key} value={key}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Budget (₹)
              <input
                required
                min="1"
                type="number"
                name="budget"
                defaultValue={profile.budget}
              />
            </label>
            <label>
              Allergens
              <input
                name="allergens"
                placeholder="e.g. peanut, dairy"
                defaultValue={profile.allergens.join(", ")}
              />
            </label>
            <button className="primary">Save preferences</button>
          </form>
        )}
        {modal === "My orders" &&
          (orders.length ? (
            orders.map((o) => (
              <div key={o.order_id} className="order">
                <b>
                  #{o.order_id} · ₹{o.total} · {o.status.replaceAll("_", " ")}
                </b>
                <p>
                  {o.items.map((i) => `${i.quantity} × ${i.name}`).join(", ")}
                </p>
                <button onClick={() => send(`track ${o.order_id}`)}>
                  Track order
                </button>
                {o.can_cancel && (
                  <button onClick={() => send(`cancel ${o.order_id}`)}>
                    Cancel order
                  </button>
                )}
              </div>
            ))
          ) : (
            <p>No orders yet.</p>
          ))}
        {error && <p role="alert">{error}</p>}
      </dialog>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
