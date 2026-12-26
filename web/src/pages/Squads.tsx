// Squads: what every club's squad is worth, and the picked club's best players on a pitch.
import { useRef, useState } from "react";
import { clubName, clubStyle, longDate, useData } from "../data";
import { SeasonColumns } from "../components/charts";
import Pitch from "../components/Pitch";
import { ClubSelect, Crest, useSeen } from "../components/ui";

export default function Squads() {
  const { season, squads, team } = useData();
  const ranked = [...season.teams].sort((a, b) => b.squad_value - a.squad_value);
  const [pick, setPick] = useState(ranked[0].name);
  const [clubs, seen] = useSeen<HTMLDivElement>(0.1);
  const detail = useRef<HTMLElement>(null);

  const club = squads.clubs[pick];
  const priced = club.players.length;
  const latest = Object.values(squads.clubs).flatMap((c) => c.players.map((p) => p.valued_on)).sort().at(-1)!;
  const price = (name: string) => `€${Math.round(team(name).squad_value)}m`;

  function choose(name: string) {
    setPick(name);
    // On small screens the pitch sits above the list, so go back up to it
    if (matchMedia("(max-width: 900px)").matches) detail.current?.scrollIntoView();
  }

  return (
    <div className="centred">
      <header className="wrap page-top">
        <h1>Squad value</h1>
        <p>The average price of each club's {squads.core_squad} most valuable players. Pick a club.</p>
      </header>

      <div className="squads">
        <div className="club-list" ref={clubs}>
          {ranked.map((c) => (
            <button key={c.name} aria-pressed={c.name === pick} onClick={() => choose(c.name)}
              style={{ ...clubStyle(c.name), "--share": seen ? c.squad_value / ranked[0].squad_value : 0 }}>
              <Crest team={c.name} />
              <b>{clubName(c.name)}</b>
              <span><i /></span>
              <span>{price(c.name)}</span>
            </button>
          ))}
        </div>

        <section className="club-detail" style={clubStyle(pick)} ref={detail}>
          <div className="club-head">
            <Crest team={pick} />
            <h2><ClubSelect label="Club" value={pick} onChange={setPick} /></h2>
            <span>{price(pick)} a player</span>
          </div>
          <Pitch team={pick} players={club.players} />
          <p>
            {priced < squads.core_squad
              ? `Some spots are empty because Transfermarkt's open data has prices for only ${priced} ${clubName(pick)} players.`
              : "The most valuable player in each position."}
          </p>
          {club.value_history.length > 1 && (
            <>
              <h3>Season by season <span>The dashed line is the league average</span></h3>
              <SeasonColumns key={pick} points={club.value_history} />
            </>
          )}
        </section>
      </div>
      <p className="squads-note">Prices from Transfermarkt, last updated {longDate(latest)}, so some summer signings may be missing.</p>
    </div>
  );
}
