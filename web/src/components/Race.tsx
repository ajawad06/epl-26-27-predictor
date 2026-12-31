// The whole season as a race. Each line is a club and its height
// is its place in the table. Matchweeks already played are real. The rest are
// played out from the model's chances, so every run ends differently.
import { useEffect, useRef, useState } from "react";
import { Crest, useSeen } from "./ui";
import { CLUB_COLOUR, clubName, useData, type Probs, type SeasonData } from "../data";

const WEEKS = 38;
const W = 1000, H = 1000; // drawing units, stretched to fit
const START = 10; // a little room before week 1, so the round line ends are not cut
const x = (week: number) => ((week - 1) / (WEEKS - 1)) * W;
const y = (place: number) => ((place + 0.5) / 20) * H;

/** Pick a result from the model's chances: 0 home win, 1 draw, 2 away win. */
function pickResult([home, draw]: Probs) {
  const r = Math.random();
  return r < home ? 0 : r < home + draw ? 1 : 2;
}

/** Every club's place (0 is top) after each matchweek, for one run of the season. */
function placesByWeek(season: SeasonData) {
  const games = [
    ...season.played.map((g) => ({ ...g, week: g.round ?? season.matchweek, res: g.hg > g.ag ? 0 : g.hg === g.ag ? 1 : 2, diff: g.hg - g.ag })),
    ...season.fixtures.map((g) => ({ ...g, week: g.round, res: pickResult(g.p), diff: 0 })),
  ];
  const score = new Map(season.teams.map((t) => [t.name, 0]));
  const places = new Map<string, number[]>(season.teams.map((t) => [t.name, []]));
  for (let week = 1; week <= WEEKS; week++) {
    for (const g of games) {
      if (g.week !== week) continue;
      // Goal difference only separates clubs that are level on points
      score.set(g.home, score.get(g.home)! + [3, 1, 0][g.res] + g.diff / 1000);
      score.set(g.away, score.get(g.away)! + [0, 1, 3][g.res] - g.diff / 1000);
    }
    [...score].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).forEach(([name], i) => places.get(name)!.push(i));
  }
  return places;
}

const linePath = (p: number[]) =>
  p.map((place, i) => {
    if (i === 0) return `M${x(1)} ${y(place)}`;
    const step = W / (WEEKS - 1) / 3;
    return `C${x(i) + step} ${y(p[i - 1])} ${x(i + 1) - step} ${y(place)} ${x(i + 1)} ${y(place)}`;
  }).join("");

export default function Race({ onWinner }: { onWinner: (team: string) => void }) {
  const { season } = useData();
  const [places, setPlaces] = useState(() => placesByWeek(season));
  const [week, setWeek] = useState(1);
  const [focus, setFocus] = useState<string | null>(null);
  const winner = [...places].find(([, p]) => p[WEEKS - 1] === 0)![0];
  const heads = useRef(new Map<string, HTMLElement>());
  const shown = useRef<SVGRectElement>(null);
  // The race waits at the start line until it is scrolled into view
  const [field, seen] = useSeen<HTMLDivElement>();
  const done = week === WEEKS;

  useEffect(() => {
    let frame = 0, start = 0;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const show = (now: number) => {
      const i = Math.min(Math.floor(now), WEEKS - 1), t = now - i;
      const ease = t * t * (3 - 2 * t);
      places.forEach((p, name) => {
        const from = p[i - 1], to = p[Math.min(i, WEEKS - 1)];
        const el = heads.current.get(name);
        if (el) { el.style.left = `${(x(now) / W) * 100}%`; el.style.top = `${(y(from + (to - from) * ease) / H) * 100}%`; }
      });
      shown.current?.setAttribute("width", String(x(now) + START));
      setWeek(Math.floor(now));
      if (now === WEEKS) onWinner(winner);
    };
    const tick = (t: number) => {
      start ||= t;
      const s = (t - start) / 1000;
      // Real matchweeks go by quickly, then the unknown ones slow down
      const now = s < 2.2 ? 1 + (s / 2.2) * (season.matchweek - 1) : season.matchweek + (s - 2.2) * 2.4;
      show(Math.min(now, WEEKS));
      if (now < WEEKS) frame = requestAnimationFrame(tick);
    };
    if (!seen) show(1);
    else if (still) show(WEEKS);
    else frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [places, winner, season.matchweek, onWinner, seen]);

  return (
    <section className="race-stage" aria-label="The season as a race">
      <div className="wrap section-top">
        <h2>{done ? `${clubName(winner)} win it` : `Matchweek ${week}`}</h2>
        <p>{week <= season.matchweek ? "Real results so far." : "Played out from our model's chances."}</p>
        <button onClick={() => { setWeek(1); setPlaces(placesByWeek(season)); }} style={{ visibility: done ? "visible" : "hidden" }}>Play it again</button>
      </div>
      <div className="race-field" ref={field} data-focus={focus ? "" : undefined}>
        <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden="true">
          <clipPath id="shown"><rect ref={shown} x={-START} width="0" height={H} /></clipPath>
          <g clipPath="url(#shown)">
            {/* The top four get their colours and are drawn last, on top of the rest */}
            {[...places].sort((a, b) => b[1][WEEKS - 1] - a[1][WEEKS - 1]).map(([name, p]) => (
              <path key={name} d={linePath(p)} style={{ "--club": CLUB_COLOUR[name] }}
                className={name === focus || (done && !focus && name === winner) ? "on" : p[WEEKS - 1] < 4 ? "top" : undefined} />
            ))}
          </g>
        </svg>
        {[...places.keys()].map((name) => (
          <span key={name} className="race-head"
            ref={(el) => { if (el) heads.current.set(name, el); }}
            onPointerEnter={() => setFocus(name)} onPointerLeave={() => setFocus(null)}>
            <Crest team={name} />
            <b>{clubName(name)}</b>
          </span>
        ))}
      </div>
    </section>
  );
}
