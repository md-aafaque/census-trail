import type { Metadata } from "next";
import { ContentPage } from "../ContentPage";
import { SourcesBody } from "./SourcesBody";

export const metadata: Metadata = {
  title: "Sources · Census Trail",
  description:
    "Every census table and map behind Census Trail, with publishers, licences, the files used, where they came from and their checksums.",
};

export default function SourcesPage() {
  return (
    <ContentPage>
      <h1 className="font-serif text-3xl font-semibold tracking-tight">Sources</h1>
      <p className="mt-3 text-ink-2">
        Every number Census Trail shows comes from the census tables below, as published, or is
        worked out from them by a method set out in the{" "}
        <a href="/methodology" className="underline underline-offset-2">
          methodology
        </a>
        . Each file was retrieved once, checksummed (SHA-256), and is never edited.
      </p>
      <p className="mt-3 text-ink-2">
        Census Trail is an independent project. It is not connected with the census office.
      </p>
      <SourcesBody />
    </ContentPage>
  );
}
