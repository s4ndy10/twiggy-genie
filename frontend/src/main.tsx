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
  Plus,
  Minus,
  X,
  ShieldCheck,
  Check,
  LoaderCircle,
  Trash2,
  Moon,
  Sun,
  UserRound,
  Utensils,
  MessageCircle,
  ArrowRight,
  ArrowLeft,
  Flame,
  ArrowDown,
  Users,
} from "lucide-react";
import "@fontsource-variable/dm-sans";
import "@fontsource-variable/outfit";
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
import { ProfilePage } from "./Profile";
import { MenuPage, Restaurant } from "./Menu";
import { OrdersPage, Tracker, active } from "./Orders";
import { Home } from "./Home";
import { Voice } from "./Voice";
import { ReadAloud } from "./ReadAloud";
import { Suggestions } from "./Suggestions";
import { GroupPage } from "./Group";

const pages = [
  ["Genie", MessageCircle],
  ["Menu", Utensils],
  ["Orders", ReceiptText],
  ["Group", Users],
  ["Profile", UserRound],
] as const;
const route = () =>
  pages.find(([name]) => location.pathname === `/${name.toLowerCase()}`)?.[0] ||
  "Home";
const ideas = [
  ["dosa", "Masala dosa"],
  ["biryani", "Biryani"],
  ["curry", "Paneer butter masala"],
  ["chaat", "Pav bhaji"],
  ["idli", "Idli sambar"],
  ["thali", "Veg thali"],
  ["rice", "Fried rice"],
];
const prompts = [
  [IndianRupee, "Under ₹300", "Find me meals under ₹300"],
  [Clock3, "In 30 minutes", "What can arrive within 30 minutes?"],
  [Flame, "Something spicy", "Show me spicy dishes"],
  [Salad, "Light & healthy", "Find me a healthy meal"],
] as const;
const toolNames: Record<string, string> = {
  search_restaurants: "Search restaurants",
  get_menu: "Read menu",
  add_to_cart: "Update cart",
  preview_order: "Preview order",
  place_order: "Place order",
  view_cart: "Read cart",
  track_order: "Track order",
  cancel_order: "Cancel order",
};

function Welcome({
  send,
  locked,
}: {
  send: (message: string) => void;
  locked: boolean;
}) {
  const slider = useRef<HTMLDivElement>(null);
  const [edge, setEdge] = useState("start");
  function slide(direction: number) {
    const el = slider.current!;
    el.scrollBy({
      left: direction * (el.firstElementChild!.clientWidth + 16) * 2,
    });
  }
  return (
    <div className="welcome">
      <div className="intro">
        <img src="/mark.svg" alt="" />
        <h1>
          What are you <em>craving?</em>
        </h1>
        <p>
          Tell me a dish, a budget, or just a mood. I’ll find your next meal.
        </p>
      </div>
      <div className="row discover">
        <h2>Explore favourites</h2>
        <div>
          <button
            disabled={edge === "start"}
            aria-label="Previous dishes"
            onClick={() => slide(-1)}
          >
            <ArrowLeft />
          </button>
          <button
            disabled={edge === "end"}
            aria-label="Next dishes"
            onClick={() => slide(1)}
          >
            <ArrowRight />
          </button>
        </div>
      </div>
      <div
        className="carousel"
        ref={slider}
        onScroll={(e) => {
          const el = e.currentTarget;
          setEdge(
            el.scrollLeft < 2
              ? "start"
              : el.scrollWidth - el.clientWidth - el.scrollLeft < 2
                ? "end"
                : "",
          );
        }}
      >
        {ideas.map(([id, name]) => (
          <button
            key={id}
            disabled={locked}
            onClick={() => send(`search ${name}`)}
          >
            <img src={`/${id}.webp`} alt="" />
            <span>
              {name}
              <ArrowUpRight />
            </span>
          </button>
        ))}
      </div>
      <div className="chips prompts">
        {prompts.map(([Icon, title, message]) => (
          <button key={title} disabled={locked} onClick={() => send(message)}>
            <Icon />
            {title}
          </button>
        ))}
      </div>
      <Suggestions enabled={!locked} choose={send} />
    </div>
  );
}

function App() {
  const [page, setPage] = useState(route);
  const [dark, setDark] = useState(
    document.documentElement.dataset.theme === "dark",
  );
  const [profile, setProfile] = useState<Profile>();
  const [cart, setCart] = useState<Cart>();
  const [orders, setOrders] = useState<Order[]>([]);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [recording, setRecording] = useState(false);
  const [language, setLanguage] = useState<"auto" | "en" | "hi">("auto");
  const [error, setError] = useState("");
  const [drawer, setDrawer] = useState(false);
  const [tracking, setTracking] = useState(true);
  const [jump, setJump] = useState(false);
  const log = useRef<HTMLDivElement>(null);
  const follow = useRef(true);
  const locked = busy || recording || !profile;
  const last = turns.at(-1);
  const approval = last?.approval;
  const count = cart?.items.reduce((n, i) => n + i.quantity, 0) || 0;
  const ongoing = orders.find(active);
  const showTracker = tracking && ongoing && !count;
  const sidebar =
    (page === "Genie" || page === "Menu") && (!!count || !!showTracker);
  const drawerRef = useRef<HTMLDialogElement>(null);
  function toggle() {
    const next = dark ? "light" : "dark";
    localStorage.setItem("theme", next);
    document.documentElement.dataset.theme = next;
    setDark(!dark);
  }
  function navigate(name: typeof page) {
    setDrawer(false);
    setError("");
    if (name !== page || location.hash) {
      history.pushState(
        null,
        "",
        name === "Home" ? "/" : "/" + name.toLowerCase(),
      );
      setPage(name);
    }
    window.scrollTo({ top: 0, behavior: "instant" });
  }
  async function refresh() {
    const [basket, list] = await Promise.all([
      api<Cart>("cart"),
      api<Order[]>("orders"),
    ]);
    setCart(basket);
    setOrders(list);
  }
  const needsSession = page !== "Home" && !profile;
  useEffect(() => {
    if (!needsSession) return;
    start()
      .then(async (p) => {
        const saved = await api<Turn[]>("genie/history");
        setTurns(saved);
        setProfile(p);
        if (location.pathname !== "/" && (!p.diet || !p.city)) {
          history.replaceState(null, "", "/profile");
          setPage("Profile");
        }
      })
      .then(refresh)
      .catch((e) => setError(e.message));
  }, [needsSession]);
  useEffect(() => {
    const pop = () => {
      setDrawer(false);
      setPage(route());
    };
    window.addEventListener("popstate", pop);
    return () => window.removeEventListener("popstate", pop);
  }, []);
  useEffect(() => {
    if (!ongoing || busy) return;
    let current = true;
    const timer = setInterval(() => {
      if (!document.hidden)
        api<Order[]>("orders")
          .then((list) => {
            if (current) setOrders(list);
          })
          .catch((e) => setError(e.message));
    }, 5000);
    return () => {
      current = false;
      clearInterval(timer);
    };
  }, [!!ongoing, busy]);
  useEffect(() => {
    if (drawer) drawerRef.current?.showModal();
    else drawerRef.current?.close();
  }, [drawer]);
  function latest() {
    const el = log.current;
    if (!el || !el.lastElementChild) return;
    const top =
      el.scrollHeight -
      Math.max(el.clientHeight, el.lastElementChild.clientHeight + 40);
    el.scrollTo({ top: Math.max(0, top) });
  }
  useEffect(() => {
    if (follow.current) latest();
  }, [turns, page]);
  async function send(message: string, label = message, stay = false) {
    const query = message.trim();
    if (!query || locked) return;
    if (!stay) navigate("Genie");
    setBusy(true);
    setError("");
    setInput("");
    follow.current = true;
    setTurns((t) => [...t, { query: label, message: "" }]);
    try {
      await chat(query, (turn) => {
        setTurns((t) => [...t.slice(0, -1), { ...turn, query: label }]);
        if (turn.tool === "place_order" && turn.orderId) setTracking(true);
        if (stay && turn.ok === false && turn.message) setError(turn.message);
      }, language === "auto" ? undefined : language);
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const actions = {
    locked,
    add: (id: string, label: string) =>
      send(`add ${id}`, `Add ${label}`, page === "Menu"),
  };
  const orderActions = {
    locked,
    cancel: (id: number) => send(`cancel ${id}`, `Cancel order #${id}`, true),
    shop: () => {
      setTracking(false);
      navigate("Menu");
    },
  };
  const basket = (
    <section className="basket panel">
      <div className="row">
        <h2>
          <ShoppingBag />
          {approval ? "Review order" : "Your cart"}
        </h2>
        {drawer && (
          <button onClick={() => setDrawer(false)} aria-label="Close cart">
            <X />
          </button>
        )}
      </div>
      {!cart?.items.length ? (
        <div className="empty">
          <ShoppingBag />
          <h3>Your cart is empty</h3>
          <button className="primary" onClick={() => navigate("Menu")}>
            Explore menu
          </button>
        </div>
      ) : (
        <>
          <p>{cart.restaurant_name}</p>
          <div className="lines">
            {cart.items.map((i) => (
              <div className="row" key={i.dish_id}>
                <div>
                  {approval && `${i.quantity} × `}
                  {i.name}
                  {!approval && (
                    <div className="stepper">
                      <button
                        disabled={locked}
                        aria-label={`Decrease ${i.name}`}
                        onClick={() =>
                          send(
                            i.quantity === 1
                              ? `remove ${i.dish_id}`
                              : `set ${i.dish_id} ${i.quantity - 1}`,
                            `Decrease ${i.name}`,
                            true,
                          )
                        }
                      >
                        {i.quantity === 1 ? <Trash2 /> : <Minus />}
                      </button>
                      {i.quantity}
                      <button
                        disabled={locked}
                        aria-label={`Increase ${i.name}`}
                        onClick={() =>
                          send(
                            `set ${i.dish_id} ${i.quantity + 1}`,
                            `Increase ${i.name}`,
                            true,
                          )
                        }
                      >
                        <Plus />
                      </button>
                    </div>
                  )}
                </div>
                <b>₹{i.subtotal}</b>
              </div>
            ))}
            <div className="row">
              <b>Total</b>
              <b>₹{cart.total}</b>
            </div>
          </div>
          <p className="meta">
            <MapPin />
            {profile?.address || "City centre"}, {profile?.city}
            <button onClick={() => navigate("Profile")}>Edit</button>
          </p>
          <p className="meta">
            <Clock3 />
            {cart.eta_minutes} min
          </p>
          {cart.issue && <p role="alert">{cart.issue}</p>}
          <button
            className="primary"
            disabled={locked || !!cart.issue}
            onClick={() =>
              approval
                ? send("yes", "Confirm order")
                : send("preview", "Review order")
            }
          >
            {approval ? `Confirm order · ₹${cart.total}` : "Review order"}{" "}
            <ArrowRight />
          </button>
          {approval && (
            <button
              className="back"
              disabled={locked}
              onClick={() => send("no", "Back to cart")}
            >
              <ArrowLeft />
              Back to cart
            </button>
          )}
        </>
      )}
    </section>
  );
  return (
    <>
      {page === "Home" ? (
        <Home
          dark={dark}
          toggle={toggle}
          open={(page, prompt) => {
            if (prompt) setInput(prompt);
            navigate(page);
          }}
        />
      ) : (
        <>
          <header>
            <div className="bar">
              <button className="brand" onClick={() => navigate("Home")}>
                <img alt="" src="/mark.svg" />
                Twiggy
              </button>
              <nav>
                {pages.map(([name, Icon]) => (
                  <a
                    key={name}
                    href={`/${name.toLowerCase()}`}
                    aria-current={page === name ? "page" : undefined}
                    onClick={(e) => {
                      if (!e.ctrlKey && !e.metaKey) {
                        e.preventDefault();
                        navigate(name);
                      }
                    }}
                  >
                    <Icon />
                    {name}
                  </a>
                ))}
              </nav>
              <div className="tools">
                <button className="city" onClick={() => navigate("Profile")}>
                  <MapPin />
                  {profile?.city || "Set city"}
                  <ChevronDown />
                </button>
                <button
                  className="round"
                  aria-label={`Switch to ${dark ? "light" : "dark"} mode`}
                  onClick={toggle}
                >
                  {dark ? <Sun /> : <Moon />}
                </button>
                <button
                  className="round"
                  aria-label="Your cart"
                  onClick={() => setDrawer(!drawer)}
                >
                  <ShoppingBag />
                  {count > 0 && <sup>{count}</sup>}
                </button>
              </div>
            </div>
          </header>
          {error && (
            <div className="notice" role="alert">
              {error}
              <button aria-label="Dismiss" onClick={() => setError("")}>
                <X />
              </button>
            </div>
          )}
          <main className={sidebar ? "split" : ""}>
            <div
              className={"content " + (page === "Genie" ? "chat" : "")}
              key={page}
            >
              {page === "Profile" && profile && (
                <ProfilePage
                  profile={profile}
                  dark={dark}
                  toggle={toggle}
                  saved={(next) => {
                    setProfile(next);
                    setTurns([]);
                    refresh().catch((e) => setError(e.message));
                  }}
                />
              )}
              {page === "Menu" && profile && (
                <MenuPage profile={profile} {...actions} />
              )}
              {page === "Orders" && (
                <OrdersPage orders={orders} {...orderActions} />
              )}
              {page === "Group" && profile && (
                <GroupPage profile={profile} checkout={() => {
                  navigate("Genie");
                  send("preview", "Review group order");
                }} />
              )}
              {page === "Genie" && (
                <>
                  <div
                    className="log"
                    ref={log}
                    onScroll={(e) => {
                      const el = e.currentTarget;
                      const distance =
                        el.scrollHeight - el.scrollTop - el.clientHeight;
                      setJump(distance > 160);
                      if (distance < 20) follow.current = true;
                    }}
                    onWheel={(e) => {
                      if (e.deltaY < 0) follow.current = false;
                    }}
                    onTouchStart={() => (follow.current = false)}
                  >
                    {!turns.length ? (
                      <Welcome send={send} locked={locked} />
                    ) : (
                      turns.map((turn, index) => (
                        <article key={index}>
                          <div className="query">{turn.query}</div>
                          <div className="by">
                            <img src="/mark.svg" alt="" />
                            Genie
                          </div>
                          {turn.trace?.map((call, i) => (
                            <details className="trace" key={i}>
                              <summary>
                                {call.ok === undefined ? (
                                  <LoaderCircle className="spin" />
                                ) : call.ok ? (
                                  <Check />
                                ) : (
                                  <X />
                                )}
                                {toolNames[call.name]}
                                {call.elapsed !== undefined && (
                                  <small>{call.elapsed} ms</small>
                                )}
                                <ChevronDown />
                              </summary>
                              <code>MCP · {call.name}</code>
                            </details>
                          ))}
                          {turn.menus?.length ? (
                            turn.menus.map((menu) => (
                              <Restaurant
                                key={menu.id}
                                menu={menu}
                                limited
                                {...actions}
                              />
                            ))
                          ) : (
                            <div className="answer">
                              {turn.message ||
                                (turn === last && busy ? "Thinking…" : "")}
                            </div>
                          )}
                          {turn.approval && turn === last && (
                            <div className="approval">
                              <button
                                disabled={locked}
                                className="primary"
                                onClick={() => send("yes")}
                              >
                                Yes, confirm order
                              </button>
                              <button
                                disabled={locked}
                                onClick={() => send("no")}
                              >
                                No, go back
                              </button>
                            </div>
                          )}
                          {turn.orderId && (
                            <button
                              className="link"
                              onClick={() => navigate("Orders")}
                            >
                              View orders <ArrowRight />
                            </button>
                          )}
                          <ReadAloud text={turn.message} language={turn.language}
                            disabled={busy || recording} />
                        </article>
                      ))
                    )}
                  </div>
                  <div className="bottom">
                    <label className="language-choice">
                      Replies
                      <select aria-label="Reply language" value={language}
                        onChange={(e) => setLanguage(e.target.value as typeof language)}>
                        <option value="auto">Auto · English / Hinglish</option>
                        <option value="en">English</option>
                        <option value="hi">Hinglish</option>
                      </select>
                    </label>
                    {jump && turns.length > 0 && (
                      <button
                        className="round jump"
                        aria-label="Scroll to bottom"
                        onClick={() => {
                          follow.current = true;
                          log.current?.scrollTo({
                            top: log.current.scrollHeight,
                          });
                        }}
                      >
                        <ArrowDown />
                      </button>
                    )}
                    <form
                      className="composer"
                      onSubmit={(e) => {
                        e.preventDefault();
                        if (!recording) send(input);
                      }}
                    >
                      {!recording && (
                        <>
                          <Sparkles />
                          <input
                            aria-label="Message Genie"
                            maxLength={1500}
                            placeholder="What sounds good?"
                            value={input}
                            onChange={(e) => setInput(e.target.value)}
                          />
                        </>
                      )}
                      {!drawer && (
                        <Voice
                          disabled={locked || !!input.trim()}
                          active={setRecording}
                          error={setError}
                          approval={!!approval}
                          submit={(message) => send(message)}
                        />
                      )}
                      {!recording && (
                        <button
                          className="send"
                          aria-label="Send"
                          disabled={locked || !input.trim()}
                        >
                          {busy ? (
                            <LoaderCircle className="spin" />
                          ) : (
                            <ArrowUp />
                          )}
                        </button>
                      )}
                    </form>
                    <small>
                      <ShieldCheck />{" "}
                      {recording
                        ? "Tap Stop & send within 30s · Transcribed by Groq"
                        : approval
                          ? "Say “yes” in a new recording to confirm."
                          : "You’ll always confirm before an order is placed."}
                    </small>
                  </div>
                </>
              )}
            </div>
            {sidebar && (
              <aside>
                {showTracker ? (
                  <Tracker order={ongoing} {...orderActions} />
                ) : (
                  !drawer && basket
                )}
              </aside>
            )}
            <dialog
              ref={drawerRef}
              aria-label="Your cart"
              className="drawer"
              onClose={() => setDrawer(false)}
              onClick={(e) => {
                if (
                  e.target === e.currentTarget &&
                  e.clientX < e.currentTarget.getBoundingClientRect().left
                )
                  setDrawer(false);
              }}
            >
              {drawer && basket}
              {error && <p role="alert">{error}</p>}
            </dialog>
          </main>
        </>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
