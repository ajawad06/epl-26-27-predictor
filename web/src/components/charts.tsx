// Charts drawn with plain SVG and HTML, so the site needs no chart library.
import { Fragment } from "react";
import { clubName, clubStyle, ordinal, pct, type ForecastRow } from "../data";
import { Crest, useSeen, useTip } from "./ui";

// Light to dark blue for a chance. The square root keeps small chances visible.
function heat(p: number) {
  const t = Math.min(1, Math.sqrt(p));
  const light = [241, 245, 251], dark = [11, 63, 134];
  return `rgb(${light.map((v, i) => Math.round(v + (dark[i] - v) * t)).join(" ")})`;
}

/** Every club against every place in the table. The darker the square, the likelier the place. */
export function PositionGrid({ rows }: { rows: ForecastRow[] }) {
  const tip = useTip();
  return (
    <div className="wrap positions">
      <p aria-hidden="true"><span />{rows.map((_, i) => <span key={i}>{i + 1}</span>)}</p>
      {rows.map((r) => {
        const likeliest = r.positions.indexOf(Math.max(...r.positions));
        return (
          <div key={r.team} role="img" aria-label={`${clubName(r.team)}: most likely ${ordinal(likeliest + 1)}, ${pct(r.positions[likeliest])}`}>
            <span className="positions-club"><Crest team={r.team} /><b>{clubName(r.team)}</b></span>
            {r.positions.map((p, i) => (
              <i key={i} style={{ background: heat(p) }} {...tip(`${clubName(r.team)} finish ${ordinal(i + 1)}: ${pct(p)}`)} />
            ))}
          </div>
        );
      })}
    </div>
  );
}

/** Elo of every club through the season, with one club in its colour. */
export function EloLines({ history, focus, onFocus }: {
  history: Record<string, [string, number][]>;
  focus: string;
  onFocus: (team: string) => void;
}) {
  const tip = useTip();
  const all = Object.values(history).flat();
  const times = all.map(([d]) => +new Date(d)), elos = all.map(([, e]) => e);
  const t0 = Math.min(...times), t1 = Math.max(...times);
  const lo = Math.min(...elos), hi = Math.max(...elos);
  const x = (d: string) => ((+new Date(d) - t0) / (t1 - t0)) * 1000;
  const y = (e: number) => 1000 - ((e - lo) / (hi - lo)) * 1000;
  // Hold the last rating to the right edge, so every line ends in the same place
  const path = (pts: [string, number][]) => pts.map(([d, e], i) => `${i ? "L" : "M"}${x(d)} ${y(e)}`).join("") + "H1000";
  const last = history[focus].at(-1)![1];

  return (
    <div className="elo" style={clubStyle(focus)}>
      <svg viewBox="0 0 1000 1000" preserveAspectRatio="none" role="img" aria-label={`Elo through the season, with ${clubName(focus)} picked out`}>
        {Object.entries(history).filter(([t]) => t !== focus).map(([t, pts]) => (
          <g key={t} onClick={() => onFocus(t)} {...tip(clubName(t))}>
            <path d={path(pts)} /><path d={path(pts)} className="hit" />
          </g>
        ))}
        <path d={path(history[focus])} className="on" />
      </svg>
      <span className="elo-end" style={{ top: `${y(last) / 10}%` }}><Crest team={focus} /><b>{Math.round(last)}</b></span>
    </div>
  );
}

/** Squad value each season as a multiple of the league average, which is the line across. */
export function SeasonColumns({ points }: { points: [number, number, number][] }) {
  const [ref, seen] = useSeen<HTMLDivElement>();
  const tip = useTip();
  const most = Math.max(1.2, ...points.map((p) => Math.exp(p[2])));
  const name = (s: number) => `${s}/${String(s + 1).slice(2)}`;
  return (
    <div className="seasons">
      <div className="seasons-field" ref={ref}>
        {points.map((p, i) => {
          // Seasons since the last one in the league. There is no value for those
          const away = i ? p[0] - points[i - 1][0] - 1 : 0;
          return (
            <Fragment key={p[0]}>
              {away > 0 && (
                <span className="seasons-away" style={{ flexGrow: away }} {...tip(`Not in the Premier League, ${name(p[0] - away)}${away > 1 ? ` to ${name(p[0] - 1)}` : ""}`)}>
                  <span>Not in the Premier League</span>
                </span>
              )}
              <i style={{ height: seen ? `${(Math.exp(p[2]) / most) * 100}%` : 0 }} {...tip(`${name(p[0])}: ${Math.exp(p[2]).toFixed(1)} times the average`)} />
            </Fragment>
          );
        })}
        <hr style={{ bottom: `${100 / most}%` }} />
      </div>
      <p><span>{name(points[0][0])}</span><span>{name(points.at(-1)![0])}</span></p>
    </div>
  );
}
