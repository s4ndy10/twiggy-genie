import { useEffect, useState } from "react";
import { Clock3, ArrowUpRight } from "lucide-react";
import { api } from "./api";

type SuggestionsData = {
  label: string; local_time: string; city: string; reason: string;
  picks: { restaurant: string; dish: { id: string; name: string; price: number } }[];
};
export function Suggestions({
  enabled, choose,
}: { enabled: boolean; choose: (message: string) => void }) {
  const [data, setData] = useState<SuggestionsData>();
  useEffect(() => {
    if (!enabled) return;
    let current = true;
    api<SuggestionsData>("suggestions")
      .then((next) => { if (current) setData(next); })
      .catch(() => {});
    return () => { current = false; };
  }, [enabled]);
  if (!data?.picks.length) return null;
  return (
    <section className="context-picks">
      <h2><Clock3 /> {data.label} · {data.local_time} IST</h2>
      <p>{data.city} · {data.reason}</p>
      <div className="chips">
        {data.picks.map(({ restaurant, dish }) => (
          <button key={dish.id} disabled={!enabled} onClick={() => choose(`search ${dish.name}`)}>
            <span>{dish.name}<small>{restaurant} · ₹{dish.price}</small></span>
            <ArrowUpRight />
          </button>
        ))}
      </div>
    </section>
  );
}
