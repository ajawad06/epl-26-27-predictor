// Small building blocks shared by every page.
import { createContext, Suspense, use, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { clubName, useData } from "../data";

/** A ref and a flag that turns true once that element is scrolled into view. */
export function useSeen<T extends HTMLElement>(threshold = 0.35) {
  const ref = useRef<T>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const watcher = new IntersectionObserver(([e]) => { if (e.isIntersecting) setSeen(true); }, { threshold });
    watcher.observe(ref.current!);
    return () => watcher.disconnect();
  }, []);
  return [ref, seen] as const;
}

// Tooltip: one floating box for the whole app
type Tip = { x: number; y: number; content: ReactNode } | null;
const TipContext = createContext<(t: Tip) => void>(() => {});

export function TipProvider({ children }: { children: ReactNode }) {
  const [tip, setTip] = useState<Tip>(null);
  return (
    <TipContext.Provider value={setTip}>
      {children}
      {tip && (
        <div className="tip" style={{ left: tip.x, top: tip.y }} role="tooltip">
          {tip.content}
        </div>
      )}
    </TipContext.Provider>
  );
}

/** Props to spread on any element so it shows a tooltip on hover or focus. */
export function useTip() {
  const setTip = useContext(TipContext);
  return (content: ReactNode) => ({
    onMouseMove: (e: React.MouseEvent) => setTip({ x: e.clientX, y: e.clientY, content }),
    onMouseLeave: () => setTip(null),
    onFocus: (e: React.FocusEvent) => {
      const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
      setTip({ x: r.left + r.width / 2, y: r.top, content });
    },
    onBlur: () => setTip(null),
  });
}

// The badges load beside the page, so the title does not wait for them
const logos = import("../logos").then((m) => m.LOGOS).catch((): Record<string, string> => ({}));

/** The club's logo. Files are named after the club, such as man-city.webp. */
export function Crest(props: { team: string; alt?: string }) {
  return <Suspense fallback={<span className="crest" />}><Badge {...props} /></Suspense>;
}

function Badge({ team, alt = "" }: { team: string; alt?: string }) {
  const name = team.toLowerCase().replace("'", "").replaceAll(" ", "-");
  return <img className="crest" src={use(logos)[name]} alt={alt} />;
}

/** A club's name in the size of the text around it, which opens a list to pick another. */
export function ClubSelect({ label, value, onChange }: { label: string; value: string; onChange: (team: string) => void }) {
  const { season } = useData();
  const names = season.teams.map((t) => t.name).sort((a, b) => clubName(a).localeCompare(clubName(b)));
  return (
    <span className="club-select">
      <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>
        {names.map((n) => <option key={n} value={n}>{clubName(n)}</option>)}
      </select>
    </span>
  );
}
