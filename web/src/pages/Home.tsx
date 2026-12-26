// Home: a poster with the trophy standing in front, the season as a race,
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
        <h1 className="poster"><span>Premier</span> <span>League</span> <span>26/27</span></h1>
        <Suspense fallback={<div className="trophy" />}>
          <Trophy champions={season.champions} season={season.season} winner={winner} />
        </Suspense>
      </section>
      <Race onWinner={setWinner} />
      <NextGames />
    </>
  );
}
