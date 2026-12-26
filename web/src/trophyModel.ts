// Downloads the trophy model. Kept apart from the 3D code so both can download
// at the same time.
import url from "./models/trophy.glb?url";

let file: Promise<ArrayBuffer> | undefined;

export function trophyModel() {
  // Low priority, so the small files the page needs go first
  file ??= fetch(url, { priority: "low" })
    .then((r) => {
      if (!r.ok) throw new Error(`The model answered ${r.status}`);
      return r.arrayBuffer();
    })
    .catch((e) => {
      file = undefined; // try again on the next visit to Home
      throw e;
    });
  return file;
}
