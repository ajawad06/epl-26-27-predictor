// About: pick two clubs and follow their game from the raw results to the final table.
import type { CSSProperties, ReactNode } from "react";
import { Link } from "react-router-dom";
import { clubName, clubStyle, coloursClash, pct, useData, type FeatureSide } from "../data";
import { Crest, useSeen } from "../components/ui";
import Versus, { usePair } from "../components/Versus";

type Pair = { home: string; away: string };

const count = (n: number) => n.toLocaleString("en-GB");

export default function About() {
  const { season } = useData();
  const a = season.about;
  const versus = usePair(season.fixtures[0]);
  const { home, away } = versus;
  const tested = a.season_test;

  return (
    <div className="centred about">
      <header className="wrap page-top">
        <h1>How it works</h1>
        <p>Pick two clubs and follow their game from old results to the final table.</p>
      </header>
      <Versus {...versus} />

      <Step title="Start with every result" text={`${count(a.matches)} Premier League games since 2005, plus what each squad was worth at the time. Every row is a season, with your two clubs' games in colour.`}>
        <Results home={home} away={away} />
      </Step>
      <Step title="Turn each club into numbers" text={`The model gets ${a.features} clues about a game, all known before kick-off. These are four of the easiest to read.`}>
        <Clues home={home} away={away} />
      </Step>
      <Step title="Turn the numbers into chances" text={`It learned from ${count(a.trained_on)} games how often clues like these end in a win, a draw or a loss.`}
        link={<Link to={`/predictor?home=${encodeURIComponent(home)}&away=${encodeURIComponent(away)}`}>See more in the Predictor</Link>}>
        <Chances home={home} away={away} />
      </Step>
      <Step title={`Play the season ${count(season.n_sims)} times`} text={`The ${season.remaining_count} games left are played over and over using chances like those. Each square is ${count(season.n_sims / 100)} of those seasons, in the champion's colour.`}
        link={<Link to="/dashboard">See the final table</Link>}>
        <Champions />
      </Step>
      <Step title="Check it against real seasons" text={`How often it picked the right result in ${a.test_matches} games from ${a.test_seasons.join(" and ")}, after learning only from earlier seasons.`}>
        <Accuracy />
        <p className="about-note">
          Asked for the final table after 160 games of each season, it got {tested.champions} of {tested.seasons} champions, {tested.top4} of {tested.seasons * 4} top four
          clubs and {tested.relegated} of {tested.seasons * 3} relegated clubs right. It knows nothing about injuries or suspensions.
        </p>
      </Step>
    </div>
  );
}

function Step({ title, text, link, children }: { title: string; text: string; link?: ReactNode; children: ReactNode }) {
  return (
    <section className="step">
      <div><h2>{title}</h2><p>{text}</p>{link}</div>
      <div>{children}</div>
    </section>
  );
}

/** Badge and name in a row, used as a key under a drawing. */
function Club({ team, style, children }: { team: string; style?: CSSProperties; children?: ReactNode }) {
  return <span className="about-club" style={style ?? clubStyle(team)}><i /><Crest team={team} />{clubName(team)}{children}</span>;
}

/** One row per season and one thin slice per game, with the two clubs' games in their colours. */
function Results({ home, away }: Pair) {
  const { season } = useData();
  const { seasons } = season.about;
  const longest = Math.max(...seasons.map((s) => s.games.length / 2));
  // The away club turns yellow when both clubs play in nearly the same colour
  const awayStyle = coloursClash(home, away) ? ({ "--club": "#f5b800" } as CSSProperties) : clubStyle(away);

  const slices = (team: string) => {
    const letter = String.fromCharCode(97 + season.teams.findIndex((t) => t.name === team));
    let d = "";
    seasons.forEach((s, y) => {
      for (let i = 0; i < s.games.length; i++) if (s.games[i] === letter) d += `M${i >> 1} ${y}h1v.78h-1z`;
    });
    return d;
  };
  return (
    <>
      <div className="results-map">
        <span>{seasons[0].season}</span>
        <svg viewBox={`0 0 ${longest} ${seasons.length}`} preserveAspectRatio="none" role="img"
          aria-label={`Every game since ${seasons[0].season}, with ${clubName(home)} and ${clubName(away)} picked out`}>
          <path className="rest" d={seasons.map((s, y) => `M0 ${y}h${s.games.length / 2}v.78h-${s.games.length / 2}z`).join("")} />
          <path style={clubStyle(home)} d={slices(home)} />
          <path style={awayStyle} d={slices(away)} />
        </svg>
        <span>{seasons.at(-1)!.season}</span>
      </div>
      <p className="about-key"><Club team={home} /><Club team={away} style={awayStyle} /></p>
    </>
  );
}

const CLUES: { key: keyof FeatureSide; label: string; fmt: (v: number) => string }[] = [
  { key: "elo", label: "Strength from past results (Elo)", fmt: (v) => v.toFixed(0) },
  { key: "value", label: "Squad value against the average", fmt: (v) => `${Math.exp(v).toFixed(1)}×` },
  { key: "form_pts", label: "Points a game, last five", fmt: (v) => v.toFixed(1) },
  { key: "form_sot", label: "Shots on target a game, last five", fmt: (v) => v.toFixed(1) },
];

function Clues({ home, away }: Pair) {
  const { predictor } = useData();
  const pair = predictor.pairs[`${home}|${away}`];
  const show = (v: number | null, fmt: (v: number) => string) => (v === null ? "None yet" : fmt(v));
  return (
    <table className="clues">
      <thead><tr><th scope="col"><Crest team={home} alt={clubName(home)} /></th><td /><th scope="col"><Crest team={away} alt={clubName(away)} /></th></tr></thead>
      <tbody>
        {CLUES.map((c) => (
          <tr key={c.key}><td>{show(pair.home[c.key], c.fmt)}</td><th scope="row">{c.label}</th><td>{show(pair.away[c.key], c.fmt)}</td></tr>
        ))}
      </tbody>
    </table>
  );
}

function Chances({ home, away }: Pair) {
  const { predictor } = useData();
  const [ref, seen] = useSeen<HTMLDivElement>();
  const { p } = predictor.pairs[`${home}|${away}`];
  const width = (i: number) => ({ width: `${(seen ? p[i] : 1 / 3) * 100}%` });
  return (
    <div className="about-chances" ref={ref}>
      <p>
        <span><b>{pct(p[0])}</b>{clubName(home)}</span>
        <span><b>{pct(p[1])}</b>Draw</span>
        <span><b>{pct(p[2])}</b>{clubName(away)}</span>
      </p>
      <div aria-hidden="true">
        <i style={{ ...clubStyle(home), ...width(0) }} />
        <i className="draw" style={width(1)} />
        <i style={{ ...clubStyle(away), ...width(2) }} />
      </div>
    </div>
  );
}

/** 100 squares shared out between the champions, so one square is 1% of the seasons. */
function Champions() {
  const { forecast } = useData().season;
  const [ref, seen] = useSeen<HTMLDivElement>();
  const byChance = [...forecast].sort((a, b) => b.p_title - a.p_title);
  // Round down, then hand the squares left over to the largest remainders
  const squares = byChance.map((r) => Math.floor(r.p_title * 100));
  const left = 100 - squares.reduce((a, b) => a + b, 0);
  byChance.map((r, i) => ({ i, rest: (r.p_title * 100) % 1 })).sort((a, b) => b.rest - a.rest).slice(0, left).forEach(({ i }) => squares[i]++);
  const winners = byChance.map((r, i) => ({ ...r, squares: squares[i] })).filter((r) => r.squares > 0);
  const cells = winners.flatMap((r) => Array<string>(r.squares).fill(r.team));
  return (
    <>
      <div className={`champions${seen ? " seen" : ""}`} ref={ref} role="img" aria-label={winners.map((r) => `${clubName(r.team)} ${pct(r.p_title)}`).join(", ")}>
        {cells.map((team, i) => <i key={i} style={{ ...clubStyle(team), transitionDelay: `${i * 9}ms` }} />)}
      </div>
      <p className="about-key">{winners.map((r) => <Club key={r.team} team={r.team}> {pct(r.p_title)}</Club>)}</p>
    </>
  );
}

function Accuracy() {
  const { accuracy } = useData().season.about;
  const [ref, seen] = useSeen<HTMLDListElement>();
  const rows = [
    { label: "Always guessing a home win", value: accuracy.guess },
    { label: "This site", value: accuracy.model, us: true },
    { label: "Bet365's odds", value: accuracy.bookmaker },
  ];
  return (
    <dl className="accuracy" ref={ref}>
      {rows.map((r) => (
        <div key={r.label} className={r.us ? "us" : undefined}>
          <dt>{r.label}</dt>
          <dd><i style={{ width: seen ? `${r.value * 100}%` : 0 }} /><b>{pct(r.value)}</b></dd>
        </div>
      ))}
    </dl>
  );
}
