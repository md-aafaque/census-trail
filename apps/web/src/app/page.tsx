import { EARLY_DATA_SCRIPT } from "@/explorer/early-data";
import { ExplorerLoader } from "@/explorer/ExplorerLoader";
import { InlineScript } from "./InlineScript";

export default function Home() {
  return (
    <>
      <InlineScript html={EARLY_DATA_SCRIPT} />
      <h1 className="sr-only">
        pop-map: India&apos;s population by district, censuses 1901 to 2011
      </h1>
      <ExplorerLoader />
    </>
  );
}
