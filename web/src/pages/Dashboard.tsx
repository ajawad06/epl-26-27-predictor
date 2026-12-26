// Dashboard: the final table we expect, every place each club could finish, Elo and the latest results.
import { useState } from "react";
import { clubName, clubStyle, pct, useData } from "../data";
import { EloLines, PositionGrid } from "../components/charts";
import { ClubSelect, Crest, useSeen, useTip } from "../components/ui";

export default function Dashboard() {
  const { season, team } = useData();
  const f = season.forecast;
  const [focus, setFocus] = useState(f[0].team);
  const [table, seen] = useSeen<HTMLOListElement>(0.05);
  const tip = useTip();
  const most = Math.max(...f.map((r) => r.exp_points));
  const latest = season.played.filter((p) => p.round === season.matchweek);

  return (
    <>
      <header className="wrap page-top">
        <h1>Final table</h1>
        <p>Solid colour is points already won. The lighter part is what we expect from the rest of the season.</p>
      </header>

      <ol className="final" ref={table}>
        {f.map((r) => {
          const now = team(r.team).points;
          return (
            <li key={r.team} tabIndex={0} style={clubStyle(r.team)}
              {...tip(<>{r.p10} to {r.p90} points in 8 of 10 seasons<br />Champions {pct(r.p_title)}, top four {pct(r.p_top4)}, down {pct(r.p_relegation)}</>)}>
              <span className="final-bar" style={{ "--share": seen ? r.exp_points / most : 0 }}>
                <i style={{ width: `${(now / r.exp_points) * 100}%` }} />
              </span>
              <Crest team={r.team} />
              <b>{clubName(r.team)}</b>
              <span className="final-points">{r.exp_points.toFixed(0)}</span>
            </li>
          );
        })}
      </ol>

      <section className="band-section">
        <div className="wrap section-top"><h2>Where each club could finish</h2><p>The darker the square, the likelier the place.</p></div>
        <PositionGrid rows={f} />
      </section>

      <section className="band-section">
        <div className="wrap section-top">
          <h2><ClubSelect label="Club" value={focus} onChange={setFocus} /></h2>
          <p>Strength this season, by Elo rating. It rises with good results and falls with bad ones.</p>
        </div>
        <EloLines history={season.elo_history} focus={focus} onFocus={setFocus} />
      </section>

      <section className="band-section">
        <div className="wrap section-top"><h2>Matchweek {season.matchweek} results</h2></div>
        <ul className="wrap results">
          {latest.map((g) => (
            <li key={g.home}>
              <Crest team={g.home} alt={clubName(g.home)} /><b>{g.hg}–{g.ag}</b><Crest team={g.away} alt={clubName(g.away)} />
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
