// Predictor: pick any two clubs and see the model's chances for that game.
import { useSearchParams } from "react-router-dom";
import { clubName, clubStyle, pct, shortDate, useData, type FeatureSide } from "../data";
import { useTip } from "../components/ui";
import Versus, { usePair } from "../components/Versus";

// The features the model compares, with plain names
const ROWS: { key: keyof FeatureSide; label: string; help: string; fmt: (v: number) => string; lowerIsBetter?: boolean }[] = [
  { key: "elo", label: "Elo rating", help: "Strength from every past result, updated after each game", fmt: (v) => v.toFixed(0) },
  { key: "value", label: "Squad value", help: "Top 15 players' market value against the league average", fmt: (v) => `${Math.exp(v).toFixed(1)}×` },
  { key: "form_pts", label: "Points per game", help: "Last five games", fmt: (v) => v.toFixed(1) },
  { key: "form_gf", label: "Goals scored", help: "Per game, last five games", fmt: (v) => v.toFixed(1) },
  { key: "form_ga", label: "Goals conceded", help: "Per game, last five games. Fewer is better", fmt: (v) => v.toFixed(1), lowerIsBetter: true },
  { key: "form_sot", label: "Shots on target", help: "Per game, last five games", fmt: (v) => v.toFixed(1) },
  { key: "form_sota", label: "Shots on target faced", help: "Per game, last five games. Fewer is better", fmt: (v) => v.toFixed(1), lowerIsBetter: true },
  { key: "venue_pts", label: "Home and away form", help: "Points per game in the last five home games (home club) or away games (away club)", fmt: (v) => v.toFixed(1) },
];

export default function Predictor() {
  const { season, predictor } = useData();
  // Home and About link here with two clubs already chosen
  const [params] = useSearchParams();
  const linked = { home: params.get("home") ?? "", away: params.get("away") ?? "" };
  const versus = usePair(predictor.pairs[`${linked.home}|${linked.away}`] ? linked : season.fixtures[0]);
  const { home, away } = versus;

  const pair = predictor.pairs[`${home}|${away}`];
  const fixture = season.fixtures.find((f) => f.home === home && f.away === away);
  const played = season.played.find((f) => f.home === home && f.away === away);

  return (
    <div className="centred">
      <h1 className="sr-only">Match predictor</h1>
      <Versus {...versus} />

      <div className="chances" role="img" aria-label={`${clubName(home)} ${pct(pair.p[0])}, draw ${pct(pair.p[1])}, ${clubName(away)} ${pct(pair.p[2])}`}>
        <span className="chance" style={{ ...clubStyle(home), width: `${pair.p[0] * 100}%` }}><b>{pct(pair.p[0])}</b></span>
        <span className="chance draw" style={{ width: `${pair.p[1] * 100}%` }}><b>{pct(pair.p[1])}</b><small>Draw</small></span>
        <span className="chance" style={{ ...clubStyle(away), width: `${pair.p[2] * 100}%` }}><b>{pct(pair.p[2])}</b></span>
      </div>
      <p className="wrap chances-note">
        {fixture
          ? `Matchweek ${fixture.round}, ${shortDate(fixture.date)} at ${fixture.stadium}.`
          : played && `Already played this season: ${clubName(home)} ${played.hg}–${played.ag} ${clubName(away)}. These are the chances if they met again now.`}
      </p>

      <section className="band-section">
        <div className="wrap section-top"><h2>Who has the edge</h2><p>The wider colour is ahead.</p></div>
        <div className="edges">
          {ROWS.map((r) => <Edge key={r.key} row={r} home={home} away={away} h={pair.home[r.key]} a={pair.away[r.key]} />)}
        </div>
      </section>
    </div>
  );
}

function Edge({ row, home, away, h, a }: { row: (typeof ROWS)[number]; home: string; away: string; h: number | null; a: number | null }) {
  const tip = useTip();
  // The home club's share of the band, after turning both values into "bigger is better"
  let share = 0.5;
  if (h !== null && a !== null) {
    let hv = row.key === "value" ? Math.exp(h) : h;
    let av = row.key === "value" ? Math.exp(a) : a;
    if (row.key === "elo") { hv -= 1200; av -= 1200; }
    if (row.lowerIsBetter) { hv = 1 / (hv + 0.3); av = 1 / (av + 0.3); }
    share = hv + av > 0 ? hv / (hv + av) : 0.5;
  }
  const show = (v: number | null) => (v === null ? "No games yet" : row.fmt(v));
  return (
    <div className="edge" {...tip(row.help)} tabIndex={0}>
      <p className="wrap"><b>{show(h)}</b><span>{row.label}</span><b>{show(a)}</b></p>
      <div className="edge-band">
        <i style={{ ...clubStyle(home), width: `${share * 100}%` }} />
        <i style={{ ...clubStyle(away), width: `${(1 - share) * 100}%` }} />
      </div>
    </div>
  );
}
