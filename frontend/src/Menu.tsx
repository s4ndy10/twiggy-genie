import { useEffect, useState } from "react";
import {
  Star,
  Clock3,
  Flame,
  Search,
  ChevronDown,
  ChevronUp,
  Plus,
  Check,
} from "lucide-react";
import { api, type Menu, type Profile } from "./api";

const cuisines = [
  "South Indian",
  "North Indian",
  "Biryani",
  "Chinese",
  "Street Food",
  "Healthy",
  "Desserts",
  "Seafood",
];
const filters = [
  ["Veg only", "diet", "veg"],
  ["Spicy", "min_spice", "3"],
  ["Within 40 min", "max_eta", "40"],
  ["4+ stars", "min_rating", "4"],
];
const pictures: Record<string, string> = {
  "veg dum biryani": "food/basmati",
  dosa: "dosa",
  biryani: "biryani",
  "pav bhaji": "chaat",
  thali: "thali",
  idli: "idli",
  "fried rice": "rice",
  "paneer butter": "curry",
  "butter chicken": "curry",
  "kadai paneer": "food/kadai",
  paneer: "paneer",
  paratha: "food/paratha",
  bhel: "food/bhel",
  chettinad: "food/chicken",
  kathi: "food/roll",
  brownie: "food/brownie",
  chole: "food/chole",
  crab: "food/crab",
  dabeli: "food/dabeli",
  "dal makhani": "food/dal",
  fish: "food/fish",
  custard: "food/fruit",
  "grilled chicken": "food/grilled",
  gulab: "food/jamun",
  jeera: "food/jeera",
  "kung pao": "food/kung",
  "lemon rice": "food/lemon",
  "medu vada": "food/vada",
  khichdi: "food/khichdi",
  "pani puri": "food/puri",
  chikki: "food/chikki",
  prawn: "food/prawn",
  quinoa: "food/salad",
  rasmalai: "food/rasmalai",
  upma: "food/upma",
  "rogan josh": "food/lamb",
  sprouts: "food/sprouts",
  "vada pav": "food/pav",
  noodles: "food/noodles",
  manchurian: "food/manchurian",
};
type Actions = { add: (id: string, label: string) => void; locked: boolean };
export function Restaurant({
  menu,
  add,
  locked,
  limited = false,
}: Actions & { menu: Menu; limited?: boolean }) {
  const [full, setFull] = useState<Menu>();
  const [expanded, setExpanded] = useState(false);
  const [error, setError] = useState("");
  async function expand() {
    if (limited && !full) {
      try {
        setFull(await api<Menu>(`restaurants/${menu.id}/menu`));
      } catch (e) {
        setError((e as Error).message);
        return;
      }
    }
    setExpanded(!expanded);
  }
  const dishes = expanded ? (full || menu).dishes : menu.dishes.slice(0, 3);
  return (
    <section className="panel restaurant">
      <div className="row">
        <div>
          <h3>{menu.name}</h3>
          <p className="meta">
            {menu.cuisine}
            <span>
              <Star />
              {menu.rating}
            </span>
            {!menu.is_open && "Closed"}
          </p>
        </div>
        {(limited || menu.dishes.length > 3) && (
          <button aria-expanded={expanded} onClick={expand}>
            {expanded ? "Show less" : "Full menu"}
            {expanded ? <ChevronUp /> : <ChevronDown />}
          </button>
        )}
      </div>
      {error && <p role="alert">{error}</p>}
      {dishes.map((d) => {
        const image = Object.entries(pictures).find(([key]) =>
          d.name.toLowerCase().includes(key),
        )?.[1];
        return (
          <div key={d.id} className="dish">
            <img src={`/${image || "food/feast"}.webp`} alt="" loading="lazy" />
            <div>
              <b>
                <i className={d.veg_type} title={d.veg_type} />
                {d.name}
              </b>
              <p className="meta">
                <span>
                  <Star />
                  {d.rating}
                </span>
                <span>
                  <Clock3 />
                  {d.eta_minutes} min
                </span>
                <span>
                  <Flame />
                  {d.spice_level < 2
                    ? "Mild"
                    : d.spice_level < 4
                      ? "Medium"
                      : "Hot"}
                </span>
              </p>
              {d.allergens.length > 0 && (
                <small>
                  Contains {d.allergens.join(", ").replaceAll("_", " ")}
                </small>
              )}
            </div>
            <div>
              <b>₹{d.price}</b>
              <button
                className="add"
                disabled={locked || !menu.is_open}
                onClick={() => add(d.id, d.name)}
              >
                Add <Plus />
              </button>
            </div>
          </div>
        );
      })}
    </section>
  );
}
export function MenuPage({
  profile,
  ...actions
}: Actions & { profile: Profile }) {
  const [query, setQuery] = useState("");
  const [price, setPrice] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [cuisine, setCuisine] = useState("");
  const [menus, setMenus] = useState<Menu[]>();
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const params = new URLSearchParams(search);
  if (cuisine) params.set("cuisine", cuisine);
  for (const [label, key, value] of filters)
    if (selected.includes(label)) params.set(key, value);
  const key = params.toString();
  useEffect(() => {
    let current = true;
    setMenus(undefined);
    setError("");
    api<Menu[]>("restaurants?" + key)
      .then((data) => {
        if (current) setMenus(data);
      })
      .catch((e) => {
        if (current) setError(e.message);
      });
    return () => {
      current = false;
    };
  }, [key]);
  return (
    <div className="page menu">
      <h1>Menu in {profile.city}</h1>
      <form
        className="search"
        onSubmit={(e) => {
          e.preventDefault();
          const q = query.trim();
          const match = cuisines.find(
            (c) => c.toLowerCase() === q.toLowerCase(),
          );
          if (match) {
            setCuisine(match);
            setQuery("");
          }
          setSearch(
            new URLSearchParams({
              q: match ? "" : q,
              ...(price ? { max_price: price } : {}),
            }).toString(),
          );
        }}
      >
        <label>
          Dish or restaurant
          <input
            placeholder="Try masala dosa"
            maxLength={100}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <label>
          Up to ₹
          <input
            type="number"
            min={1}
            value={price}
            placeholder={String(profile.budget)}
            onChange={(e) => setPrice(e.target.value)}
          />
        </label>
        <button className="primary">
          <Search />
          Search
        </button>
      </form>
      <div className="chips">
        {filters.map(([name]) => (
          <button
            key={name}
            aria-pressed={selected.includes(name)}
            onClick={() =>
              setSelected(
                selected.includes(name)
                  ? selected.filter((x) => x !== name)
                  : [...selected, name],
              )
            }
          >
            {selected.includes(name) && <Check />}
            {name}
          </button>
        ))}
        {cuisines.map((c) => (
          <button
            key={c}
            aria-pressed={cuisine === c}
            onClick={() => setCuisine(cuisine === c ? "" : c)}
          >
            {c}
          </button>
        ))}
      </div>
      <div className="row summary">
        <p>
          {error ||
            (!menus
              ? "Finding restaurants…"
              : menus.length
                ? `${menus.length} restaurants open`
                : "No matches. Try a different dish or filter.")}
        </p>
        {(key || query || price) && (
          <button
            onClick={() => {
              setQuery("");
              setPrice("");
              setSearch("");
              setSelected([]);
              setCuisine("");
            }}
          >
            Clear filters
          </button>
        )}
      </div>
      {menus?.map((m) => (
        <Restaurant key={m.id} menu={m} {...actions} />
      ))}
    </div>
  );
}
