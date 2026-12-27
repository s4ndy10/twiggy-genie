import { useEffect, useState } from "react";
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  Check,
  Mic,
  Moon,
  Plus,
  Sparkles,
  Sun,
} from "lucide-react";
import "@fontsource-variable/playfair-display/wght-italic.css";
import "./home.css";

const slides = [
  ["hero", "Dum biryani"],
  ["snacks", "Chole bhature"],
  ["sweet", "Gulab jamun"],
];
const steps = [
  [
    "Ask Genie",
    "Type or tap the mic. Try “Find a spicy dosa under ₹300.” Genie checks open restaurants near you.",
  ],
  [
    "Make it yours",
    "Compare prices and delivery estimates. Say “Add the first one” or change quantities in your cart.",
  ],
  [
    "Review and confirm",
    "Check the address, dishes and total. Confirm with a tap or record a separate “yes” to order.",
  ],
  [
    "Follow your order",
    "See when the kitchen accepts your order, starts cooking and sends it out. You can cancel before cooking starts.",
  ],
];
const suggestions = [
  ["South Indian", "Find a vegetarian South Indian breakfast under ₹300"],
  ["In a hurry", "Show me meals that can arrive within 30 minutes"],
  ["Spicy", "I want spicy noodles without peanuts"],
  ["Dessert", "Find me something sweet under ₹200"],
];
const rules = [
  [
    "What if I have a food allergy?",
    "Set your allergens in Profile. Twiggy checks the listed ingredients when searching, adding a dish and checking out. If it can’t verify an allergen, it blocks ordering.",
  ],
  [
    "Can Genie spend more than my budget?",
    "Your saved budget caps the cart. You can lower the limit for a meal in chat or change your default in Profile. Orders over ₹2,000 require a second confirmation.",
  ],
  [
    "Can I order by voice?",
    "Yes. Tap the mic in Genie, speak, then tap Stop & send. Groq transcribes your recording. Review the order first, then record a separate “yes” to approve it.",
  ],
  [
    "Can Genie place an order on its own?",
    "No. Each preview is tied to your cart and expires in five minutes. Editing the cart or profile means you’ll need a fresh preview.",
  ],
  [
    "Will I be charged?",
    "No. Twiggy is a demo with a sample menu and simulated deliveries. You can try every step without a payment or an actual delivery.",
  ],
];
type Props = {
  dark: boolean;
  toggle: () => void;
  open: (
    page: "Genie" | "Menu" | "Profile" | "Orders",
    prompt?: string,
  ) => void;
};
export function Home({ dark, toggle, open }: Props) {
  const [slide, setSlide] = useState(0);
  const [taste, setTaste] = useState(0);
  const [step, setStep] = useState(0);
  useEffect(() => {
    const section = document.getElementById(location.hash.slice(1));
    if (section) section.scrollIntoView({ behavior: "instant" });
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries)
          if (entry.isIntersecting)
            setStep(Number((entry.target as HTMLElement).dataset.step));
      },
      { rootMargin: "-36% 0px -36% 0px" },
    );
    document
      .querySelectorAll("[data-step]")
      .forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);
  return (
    <div className="home" id="top">
      <header>
        <div className="bar">
          <a href="#top" className="brand">
            <img src="/mark.svg" alt="" />
            Twiggy
          </a>
          <nav>
            <a href="#how">How it works</a>
            <a href="#taste">Your taste</a>
            <a href="#rules">Safety</a>
            <button onClick={() => open("Menu")}>Menu</button>
          </nav>
          <div className="tools">
            <button
              className="round"
              aria-label={`Switch to ${dark ? "light" : "dark"} mode`}
              onClick={toggle}
            >
              {dark ? <Sun /> : <Moon />}
            </button>
            <button className="primary" onClick={() => open("Genie")}>
              Open Genie <ArrowUpRight />
            </button>
          </div>
        </div>
      </header>
      <div className="hero">
        <div className="scene">
          <img
            key={slide}
            alt={slides[slide][1]}
            src={`/food/${slides[slide][0]}.webp`}
          />
        </div>
        <div className="pitch">
          <div className="eyebrow">
            <Sparkles /> Meet Genie
          </div>
          <h1>
            Your cravings,
            <br />
            <em>in your words.</em>
          </h1>
          <p>
            Tell Twiggy’s food assistant what sounds good. Genie finds dishes
            that fit your taste, diet and budget.
          </p>
          <div className="cta">
            <button className="primary" onClick={() => open("Genie")}>
              <Mic />
              Ask Genie
            </button>
            <button onClick={() => open("Menu")}>
              Explore menu <ArrowRight />
            </button>
          </div>
        </div>
        <div className="heroEnd">
          <a href="#how">
            <ArrowDown />
            Scroll to explore
          </a>
          <div className="slider">
            <span aria-live="polite">{slides[slide][1]}</span>
            <div>
              {slides.map(([key, name], index) => (
                <button
                  key={key}
                  aria-label={name}
                  aria-pressed={index === slide}
                  onClick={() => setSlide(index)}
                />
              ))}
            </div>
            <button
              className="round"
              aria-label="Previous photo"
              onClick={() =>
                setSlide((slide + slides.length - 1) % slides.length)
              }
            >
              <ArrowLeft />
            </button>
            <button
              className="round"
              aria-label="Next photo"
              onClick={() => setSlide((slide + 1) % slides.length)}
            >
              <ArrowRight />
            </button>
          </div>
        </div>
      </div>
      <div className="stats">
        {[
          ["3,000", "dishes"],
          ["120", "restaurants"],
          ["6", "cities"],
        ].map(([n, title]) => (
          <span key={title}>
            <b>{n}</b>
            {title}
          </span>
        ))}
      </div>
      <section id="how" className="how">
        <div className="story">
          <div className="eyebrow">How it works</div>
          <h2>
            From the first <em>“I’m hungry.”</em>
          </h2>
          <img
            key={step}
            loading="lazy"
            alt=""
            src={`/food/${["spices", "snacks", "feast", "sweet"][step]}.webp`}
          />
        </div>
        <div>
          {steps.map(([title, copy], index) => (
            <div
              key={title}
              data-step={index}
              className={index === step ? "current" : ""}
            >
              <span>0{index + 1}</span>
              <h3>{title}</h3>
              <p>{copy}</p>
            </div>
          ))}
        </div>
      </section>
      <section id="taste">
        <div>
          <div className="eyebrow">Your taste</div>
          <h2>
            What’s on <em>your mind?</em>
          </h2>
          <p>
            Set your diet, allergies and spending limit once. Genie uses them
            every time you search.
          </p>
          <button className="link" onClick={() => open("Profile")}>
            Set up your profile <ArrowRight />
          </button>
        </div>
        <div className="sample">
          <div className="chips">
            {suggestions.map(([name], index) => (
              <button
                key={name}
                aria-pressed={taste === index}
                onClick={() => setTaste(index)}
              >
                {index === taste && <Check />}
                {name}
              </button>
            ))}
          </div>
          <blockquote key={taste}>“{suggestions[taste][1]}”</blockquote>
          <button
            className="primary"
            onClick={() => open("Genie", suggestions[taste][1])}
          >
            Try this prompt <ArrowUpRight />
          </button>
        </div>
      </section>
      <section id="rules">
        <div>
          <div className="eyebrow">Safety</div>
          <h2>
            You’re in <em>control.</em>
          </h2>
        </div>
        <div>
          {rules.map(([question, answer]) => (
            <details key={question}>
              <summary>
                {question}
                <Plus />
              </summary>
              <p>{answer}</p>
            </details>
          ))}
        </div>
      </section>
      <footer>
        <a href="#top" className="brand">
          <img src="/mark.svg" alt="" />
          Twiggy
        </a>
        <small>Demo only · No real payments or deliveries</small>
        <div>
          {(["Genie", "Menu", "Orders", "Profile"] as const).map((name) => (
            <button key={name} onClick={() => open(name)}>
              {name}
            </button>
          ))}
        </div>
      </footer>
    </div>
  );
}
