import { useEffect, useState } from "react";
import { Copy, Users, Plus, Minus, ArrowRight } from "lucide-react";
import { api, type Menu, type Profile } from "./api";
import "./group.css";

type Group = {
  id: string; title: string; version: number; status: string; is_host: boolean;
  city: string; budget: number; restaurant: string; issue?: string; total: number;
  invite?: string;
  members: { name: string; is_you: boolean; diet: string; allergens: string[] }[];
  menu: { id: string; name: string; price: number }[];
  items: {
    dish_id: string; name: string; quantity: number; subtotal: number;
    member: string; is_yours: boolean;
  }[];
};

export function GroupPage({ profile, checkout }: { profile: Profile; checkout: () => void }) {
  const [invite, setInvite] = useState(() => new URLSearchParams(location.hash.slice(1)).get("join") || "");
  const [group, setGroup] = useState<Group>();
  const [groups, setGroups] = useState<{ id: string; title: string; status: string }[]>([]);
  const [menus, setMenus] = useState<Menu[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [share, setShare] = useState("");
  async function open(id: string) {
    const next = await api<Group>(`groups/${id}`);
    setGroup(next);
    setShare(sessionStorage.getItem(`twiggy-group-link-${id}`) || "");
  }
  function remember(next: Group) {
    setGroup(next);
    setInvite("");
    history.replaceState(null, "", "/group");
    if (next.invite) {
      const link = `${location.origin}/group#join=${encodeURIComponent(next.invite)}`;
      sessionStorage.setItem(`twiggy-group-link-${next.id}`, link);
      setShare(link);
    }
  }
  useEffect(() => {
    api<Menu[]>("restaurants").then(setMenus).catch((e) => setError(e.message));
    api<typeof groups>("groups").then(setGroups).catch((e) => setError(e.message));
  }, [profile]);
  useEffect(() => {
    if (!group || busy || group.status !== "OPEN") return;
    let current = true;
    const timer = setInterval(() => {
      if (!document.hidden) api<Group>(`groups/${group.id}`)
        .then((next) => { if (current) setGroup(next); })
        .catch((e) => { if (current) setError(e.message); });
    }, 4000);
    return () => { current = false; clearInterval(timer); };
  }, [group?.id, group?.status, busy]);
  async function act(action: () => Promise<void>) {
    setBusy(true); setError(""); setNotice("");
    try { await action(); }
    catch (e) {
      setError((e as Error).message);
      if (group) await open(group.id).catch(() => {});
    } finally { setBusy(false); }
  }
  async function edit(dish_id: string, quantity: number) {
    await act(async () => {
      setGroup(await api<Group>(`groups/${group!.id}/items`, "PUT", {
        dish_id, quantity, version: group!.version,
      }));
    });
  }
  return (
    <div className="page group-page">
      <h1><Users /> Order together</h1>
      <p>Friends add their own items. One restaurant, one shared budget, one host checkout.</p>
      {error && <p className="notice" role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {!group && (invite ? (
        <form className="panel" onSubmit={(e) => {
          e.preventDefault();
          const name = String(new FormData(e.currentTarget).get("name"));
          act(async () => remember(await api<Group>("groups/join", "POST", { invite, name })));
        }}>
          <h2>You're invited</h2>
          <p>Your saved diet and allergies will be visible to this group and applied
            to the whole shared meal. Delivery is to the host's city and address.
            Update Profile before joining if needed, then reopen this invite.</p>
          <label>Your name<input name="name" required maxLength={40} /></label>
          <p>Joining as {profile.diet}; exclusions: {profile.allergens.join(", ") || "none"}.</p>
          <button className="primary" disabled={busy}>Join group</button>
        </form>
      ) : (
        <>
          {!!groups.length && <section className="panel">
            <h2>Your groups</h2>
            {groups.map((g) => <button key={g.id} disabled={busy}
              onClick={() => act(() => open(g.id))}>{g.title} · {g.status} <ArrowRight /></button>)}
          </section>}
          <form className="panel" onSubmit={(e) => {
            e.preventDefault();
            const data = new FormData(e.currentTarget);
            act(async () => remember(await api<Group>("groups", "POST", {
              title: data.get("title"), name: data.get("name"),
              restaurant_id: data.get("restaurant"), budget: Number(data.get("budget")),
            })));
          }}>
            <h2>Start a group</h2>
            <label>Group name<input name="title" defaultValue="Dinner with friends" required maxLength={80} /></label>
            <label>Your name<input name="name" required maxLength={40} /></label>
            <label>Restaurant<select name="restaurant" required>
              <option value="">Choose a restaurant</option>
              {menus.map((m) => <option value={m.id} key={m.id}>{m.name} · {m.cuisine}</option>)}
            </select></label>
            <label>Shared budget (₹)<input name="budget" type="number" min={1}
              max={Math.min(profile.budget, 100000)} defaultValue={profile.budget} required /></label>
            <p>Maximum ₹{profile.budget}. Increase your Profile budget first if needed.
              Your preferences and each friend's preferences are captured when joining.
              Invitations expire after 24 hours.</p>
            <button className="primary" disabled={busy || !menus.length}>Create group link</button>
          </form>
        </>
      ))}
      {group && (
        <>
          <section className="panel">
            <div className="row"><h2>{group.title}</h2><span>{group.status}</span></div>
            <p>{group.restaurant} · {group.city} · ₹{group.budget} shared limit</p>
            {share && group.status === "OPEN" && (
              <div className="share-link">
                <input aria-label="Group invite link" value={share} readOnly />
                <button onClick={() => act(async () => {
                  await navigator.clipboard.writeText(share);
                  setNotice("Invite copied. Send it to your friends.");
                })}><Copy /> Copy link</button>
              </div>
            )}
            <h3>Who's joining</h3>
            {group.members.map((m, i) => <p key={i}>
              {m.name}{m.is_you ? " (you)" : ""} · {m.diet}
              {m.allergens.length ? ` · excludes ${m.allergens.join(", ")}` : ""}
            </p>)}
            <small>Preferences are captured on joining; all dishes must suit everyone.
              Group changes refresh every four seconds.</small>
          </section>
          <section className="panel">
            <h2>Shared basket · ₹{group.total}</h2>
            {!group.items.length && <p>No contributions yet. Add something below.</p>}
            {group.items.map((i, index) => <div className="row group-item" key={index}>
              <div><b>{i.quantity} × {i.name}</b><small>{i.member}</small></div>
              <b>₹{i.subtotal}</b>
              {i.is_yours && group.status === "OPEN" && (
                <div className="stepper">
                  <button aria-label={`Remove one ${i.name}`} disabled={busy}
                    onClick={() => edit(i.dish_id, i.quantity - 1)}><Minus /></button>
                  <button aria-label={`Add one ${i.name}`} disabled={busy || i.quantity >= 99}
                    onClick={() => edit(i.dish_id, i.quantity + 1)}><Plus /></button>
                </div>
              )}
            </div>)}
            {group.issue && <p role="alert">{group.issue}</p>}
            {group.is_host && group.status === "OPEN" && (
              <button className="primary" disabled={busy || !group.items.length || !!group.issue}
                onClick={() => act(async () => {
                  await api(`groups/${group.id}/checkout`, "POST", { version: group.version });
                  checkout();
                })}>Move to my cart & review <ArrowRight /></button>
            )}
            <p>{group.status === "CHECKOUT"
              ? "The basket is with the host. The host reviews and confirms the order in Genie."
              : "Only the host can check out. Moving the basket locks further contributions; no order is placed until the host confirms."}</p>
          </section>
          {group.status === "OPEN" && (
            <section className="panel">
              <h2>Menu for everyone</h2>
              {!group.menu.length && <p>No dishes match everyone's preferences at this restaurant.</p>}
              {group.menu.map((d) => {
                const quantity = group.items.find((i) => i.is_yours && i.dish_id === d.id)?.quantity || 0;
                return <div className="row group-item" key={d.id}>
                  <span>{d.name}</span><b>₹{d.price}</b>
                  <button disabled={busy || quantity >= 99 || !!group.issue}
                    onClick={() => edit(d.id, quantity + 1)}>Add <Plus /></button>
                </div>;
              })}
            </section>
          )}
          <button onClick={() => {
            setGroup(undefined); setShare("");
            api<typeof groups>("groups").then(setGroups).catch((e) => setError(e.message));
          }}>Back to groups</button>
        </>
      )}
    </div>
  );
}
