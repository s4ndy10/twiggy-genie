import { useState } from "react";
import { Check, ReceiptText, MapPin, Clock3 } from "lucide-react";
import type { Order } from "./api";

const stages: Record<string, string> = {
  PLACED: "Order placed",
  ACCEPTED: "Accepted",
  PREPARING: "Cooking",
  OUT_FOR_DELIVERY: "On the way",
  DELIVERED: "Delivered",
};
export const active = (order: Order) =>
  !["CANCELLED", "DELIVERED"].includes(order.status);
const time = (value: string) =>
  new Date(value).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
type Props = {
  orders: Order[];
  cancel: (id: number) => void;
  locked: boolean;
  shop: () => void;
};

export function Tracker({
  order,
  cancel,
  locked,
  shop,
}: { order: Order } & Omit<Props, "orders">) {
  const index = Object.keys(stages).indexOf(order.status);
  return (
    <section className="tracker panel">
      <p>
        Order #{order.order_id} · {time(order.placed_at)}
      </p>
      <h2>{stages[order.status] || "Cancelled"}</h2>
      {active(order) && (
        <p className="meta">
          <Clock3 />
          Estimated delivery · {order.eta_minutes} min
        </p>
      )}
      {index >= 0 && (
        <ol>
          {Object.values(stages).map((label, i) => (
            <li
              key={label}
              className={i <= index ? "reached" : ""}
              aria-current={i === index ? "step" : undefined}
            >
              <span>{i <= index && <Check />}</span>
              {label}
            </li>
          ))}
        </ol>
      )}
      <div className="lines">
        {order.items.map((i) => (
          <div key={i.dish_id} className="row">
            <span>
              {i.quantity} × {i.name}
            </span>
            ₹{i.subtotal}
          </div>
        ))}
        <div className="row">
          <b>Total</b>
          <b>₹{order.total}</b>
        </div>
      </div>
      <p className="meta">
        <MapPin />
        {order.address || "City centre"}, {order.city}
      </p>
      <div className="row">
        {order.can_cancel && (
          <button
            className="secondary"
            disabled={locked}
            onClick={() => cancel(order.order_id)}
          >
            Cancel order
          </button>
        )}
        <button onClick={shop}>Browse menu</button>
      </div>
    </section>
  );
}
export function OrdersPage({ orders, ...props }: Props) {
  const [id, setId] = useState<number>();
  const selected = orders.find((o) => o.order_id === id) || orders[0];
  return (
    <div className="page orders">
      <h1>Your orders</h1>
      {!selected ? (
        <div className="empty">
          <ReceiptText />
          <h2>No orders yet</h2>
          <button className="primary" onClick={props.shop}>
            Browse menu
          </button>
        </div>
      ) : (
        <div className="columns">
          <div className="history">
            {orders.map((o) => (
              <button
                key={o.order_id}
                aria-pressed={o === selected}
                onClick={() => setId(o.order_id)}
              >
                <span className="row">
                  <b>
                    #{o.order_id} · {o.items[0]?.name}
                    {o.items.length > 1 ? ` +${o.items.length - 1}` : ""}
                  </b>
                  ₹{o.total}
                </span>
                <small className="row">
                  {time(o.placed_at)}
                  <span>{stages[o.status] || "Cancelled"}</span>
                </small>
              </button>
            ))}
          </div>
          <Tracker key={selected.order_id} order={selected} {...props} />
        </div>
      )}
    </div>
  );
}
