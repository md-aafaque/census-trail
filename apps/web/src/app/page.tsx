import { ExplorerLoader } from "@/explorer/ExplorerLoader";

export default function Home() {
  return (
    <>
      <h1 className="sr-only">
        pop-map: India&apos;s population by district, censuses 1901 to 2011
      </h1>
      <ExplorerLoader />
    </>
  );
}
