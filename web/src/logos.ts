// Every club badge, packed into one file with the code so they are not
// downloaded one by one. To add a club, put its badge in the logos folder.
const files = import.meta.glob<string>("./logos/*.webp", { eager: true, query: "?inline", import: "default" });

export const LOGOS: Record<string, string> = Object.fromEntries(
  Object.entries(files).map(([path, picture]) => [path.replace("./logos/", "").replace(".webp", ""), picture]),
);
