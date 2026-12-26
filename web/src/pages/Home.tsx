// Home: a poster with the trophy cutting through the title, the season as a race,
// then the next round of games.
import { lazy, Suspense, useState } from "react";
import NextGames from "../components/NextGames";
import Race from "../components/Race";
import { useData } from "../data";

// The 3D code is large, so it loads after the page
const Trophy = lazy(() => import("../components/Trophy"));

export default function Home() {
  const { season } = useData();
  // The ribbons start in our pick's colour, then follow the winner of the race
  const [winner, setWinner] = useState(season.forecast[0].team);

  return (
    <>
      <section className="stage">
        {/* The trophy stands between the words, and in place of the slash in 26/27 */}
        <h1 className="poster" aria-label="Premier League 26/27">
          {["Premier", "League", "26", "27"].map((part) => <span key={part} aria-hidden="true">{part}</span>)}
        </h1>
        <Suspense fallback={<div className="trophy" />}>
          <Trophy champions={season.champions} season={season.season} winner={winner} />
        </Suspense>
      </section>
      <Race onWinner={setWinner} />
      <NextGames />
    </>
  );
}
