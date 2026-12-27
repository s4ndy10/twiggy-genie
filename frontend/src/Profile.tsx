import { useEffect, useState } from "react";
import {
  Leaf,
  Egg,
  Carrot,
  Utensils,
  Check,
  MapPin,
  UserRound,
  LogOut,
  Sun,
  Moon,
} from "lucide-react";
import { account, api, type Profile } from "./api";

const diets = [
  ["veg", "Vegetarian", "No meat, fish or eggs", Leaf],
  ["eggetarian", "Eggetarian", "Vegetarian with eggs", Egg],
  ["jain", "Jain", "Jain-friendly dishes only", Carrot],
  ["nonveg", "Everything", "Includes meat and seafood", Utensils],
] as const;
const exclusions = [
  "dairy",
  "egg",
  "gluten",
  "peanut",
  "shellfish",
  "soy",
  "tree_nut",
];
const cities = ["Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune"];

export function ProfilePage({
  profile,
  saved,
  dark,
  toggle,
}: {
  profile: Profile;
  saved: (value: Profile) => void;
  dark: boolean;
  toggle: () => void;
}) {
  const [diet, setDiet] = useState(profile.diet || "veg");
  const [avoid, setAvoid] = useState(profile.allergens);
  const [email, setEmail] = useState<string | null>(null);
  const [mode, setMode] = useState<"signup" | "login" | null>(null);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    api<{ email: string | null }>("auth/me")
      .then((me) => setEmail(me.email))
      .catch((e) => setError(e.message));
  }, []);
  async function save(form: HTMLFormElement) {
    setSaving(true);
    setError("");
    setStatus("");
    const data = new FormData(form);
    const allergens = [
      ...avoid.filter((a) => exclusions.includes(a)),
      ...String(data.get("other"))
        .split(",")
        .map((x) => x.trim())
        .filter(Boolean),
    ];
    try {
      const address = data.get("address") || null;
      const next = await api<Profile>("profile", "PATCH", {
        diet,
        allergens,
        city: data.get("city"),
        budget: Number(data.get("budget")),
        ...(address !== profile.address ? { address } : {}),
      });
      saved(next);
      setAvoid(next.allergens);
      setStatus("Preferences saved");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  }
  return (
    <div className="page profile">
      <h1>Your profile</h1>
      <div className="account panel">
        <UserRound />
        <div>
          <b>{email || "Guest profile"}</b>
          <p>
            {email ? "Signed in" : "Preferences saved for this browser session"}
          </p>
        </div>
        {email ? (
          <button
            onClick={() => account("logout").catch((e) => setError(e.message))}
          >
            <LogOut />
            Log out
          </button>
        ) : (
          <button onClick={() => setMode(mode ? null : "login")}>
            {mode ? "Back" : "Log in"}
          </button>
        )}
      </div>
      {mode && (
        <form
          className="panel"
          onSubmit={(e) => {
            e.preventDefault();
            setError("");
            account(
              mode,
              Object.fromEntries(new FormData(e.currentTarget)),
            ).catch((e) => setError(e.message));
          }}
        >
          <h2>{mode === "login" ? "Log in" : "Create an account"}</h2>
          <p>Switching accounts opens a separate profile and cart.</p>
          <label>
            Email
            <input name="email" type="email" required autoComplete="email" />
          </label>
          <label>
            Password
            <input
              required
              name="password"
              type="password"
              minLength={8}
              maxLength={128}
              autoComplete={
                mode === "login" ? "current-password" : "new-password"
              }
            />
          </label>
          <div className="row">
            <button className="primary">
              {mode === "login" ? "Log in" : "Sign up"}
            </button>
            <button
              type="button"
              onClick={() => setMode(mode === "login" ? "signup" : "login")}
            >
              {mode === "login" ? "Create account" : "Already registered?"}
            </button>
          </div>
        </form>
      )}
      {error && <p role="alert">{error}</p>}
      <form
        onChange={() => setStatus("")}
        onSubmit={(e) => {
          e.preventDefault();
          save(e.currentTarget);
        }}
      >
        <section className="panel">
          <h2>Eating preferences</h2>
          <div className="diets">
            {diets.map(([key, title, detail, Icon]) => (
              <button
                key={key}
                type="button"
                aria-pressed={diet === key}
                onClick={() => {
                  setDiet(key);
                  setStatus("");
                }}
              >
                <Icon />
                <span>
                  {title}
                  <small>{detail}</small>
                </span>
                {diet === key && <Check />}
              </button>
            ))}
          </div>
          <h3>Allergies</h3>
          <p>Genie filters out dishes that list these ingredients.</p>
          <div className="chips">
            {exclusions.map((a) => (
              <button
                type="button"
                key={a}
                aria-pressed={avoid.includes(a)}
                onClick={() => {
                  setStatus("");
                  setAvoid(
                    avoid.includes(a)
                      ? avoid.filter((x) => x !== a)
                      : [...avoid, a],
                  );
                }}
              >
                {avoid.includes(a) && <Check />}
                {a === "tree_nut"
                  ? "Tree nuts"
                  : a[0].toUpperCase() + a.slice(1)}
              </button>
            ))}
          </div>
          <label>
            Other allergens
            <input
              key={profile.allergens.join(",")}
              name="other"
              defaultValue={profile.allergens
                .filter((a) => !exclusions.includes(a))
                .join(", ")}
              placeholder="Separate with commas"
            />
          </label>
          <small>
            Ordering is blocked when the menu can’t verify an allergen.
          </small>
        </section>
        <section className="panel">
          <h2>
            <MapPin /> Delivery & budget
          </h2>
          <div className="fields">
            <label>
              City
              <select name="city" defaultValue={profile.city || cities[0]}>
                {cities.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </label>
            <label>
              Budget per order (₹)
              <input
                type="number"
                min={1}
                required
                name="budget"
                defaultValue={profile.budget}
              />
            </label>
          </div>
          <label>
            Delivery address
            <input
              name="address"
              maxLength={500}
              defaultValue={profile.address || ""}
              placeholder="Optional · defaults to the city centre"
            />
          </label>
        </section>
        <div className="row panel">
          <b>Appearance</b>
          <button type="button" className="secondary" onClick={toggle}>
            {dark ? <Moon /> : <Sun />}
            {dark ? "Dark" : "Light"}
          </button>
        </div>
        <div className="row">
          <button className="primary" disabled={saving}>
            Save changes
          </button>
          <span role="status">{status}</span>
        </div>
        {error && !mode && <p role="alert">{error}</p>}
      </form>
    </div>
  );
}
