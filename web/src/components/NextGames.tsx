// The next round of games. Each game is a band split between the two clubs:
// the wider a club's colour, the likelier its win. The gap between them is the draw.
import { Link } from "react-router-dom";
import { Crest, useSeen } from "./ui";
import { clubName, clubStyle, pct, useData } from "../data";

// Kick-off as shown at the ground, for example "Sat 12:30"
const kickoff = (iso: string) =>
  new Date(iso.replace(" ", "T")).toLocaleString("en-GB", { weekday: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" }).replace(",", "");

export default function NextGames() {
  const { season } = useData();
  const [list, seen] = useSeen<HTMLUListElement>();
  const round = Math.min(...season.fixtures.map((g) => g.round));
  const games = season.fixtures.filter((g) => g.round === round);

  const side = (team: string, chance: number) => (
    <span className="game-side" style={{ ...clubStyle(team), width: `${(seen ? chance : 0.375) * 100}%` }}>
      {clubName(team)}
    </span>
  );

  return (
    <section className="next-games">
      <div className="wrap section-top">
        <h2>Next up, matchweek {round}</h2>
        <p>The wider the colour, the likelier the win.</p>
      </div>
      <ul ref={list}>
        {games.map((g) => (
          <li key={g.home}>
            <Link to={`/predictor?home=${encodeURIComponent(g.home)}&away=${encodeURIComponent(g.away)}`}
              aria-label={`${clubName(g.home)} ${pct(g.p[0])}, draw ${pct(g.p[1])}, ${clubName(g.away)} ${pct(g.p[2])}`}>
              {side(g.home, g.p[0])}
              <span className="game-gap" style={{ width: `${(seen ? g.p[1] : 0.25) * 100}%` }}>
                <Crest team={g.home} /><time>{kickoff(g.kickoff)}</time><Crest team={g.away} />
              </span>
              {side(g.away, g.p[2])}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
