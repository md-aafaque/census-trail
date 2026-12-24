import type { Metadata } from "next";
import type { ReactNode } from "react";
import { ContentPage } from "../ContentPage";

export const metadata: Metadata = {
  title: "Methodology · Census Trail",
  description:
    "How Census Trail turns the census tables into the figures on the map: kinds of figure, formulas, growth across gaps, density on the area counted, years between censuses, comparisons and checks.",
};

function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section id={id} className="mt-10 scroll-mt-6">
      <h2 className="font-serif text-2xl font-semibold tracking-tight">{title}</h2>
      <div className="mt-3 grid gap-3 leading-7 text-ink [&_li]:ml-5 [&_li]:list-disc">
        {children}
      </div>
    </section>
  );
}

const Formula = ({ children }: { children: ReactNode }) => (
  <p className="rounded-lg bg-sunken px-4 py-2.5 font-mono text-sm">{children}</p>
);

export default function MethodologyPage() {
  return (
    <ContentPage>
      <h1 className="font-serif text-3xl font-semibold tracking-tight">Methodology</h1>
      <p className="mt-3 text-ink-2">
        How Census Trail turns the census tables into the figures on the map. Every figure can be
        traced to its table, row and column: open a place, then select ⓘ beside any number.
      </p>

      <Section id="sources" title="Where the figures come from">
        <p>
          Population, males and females for every district from 1901 to 2011 come from Census of
          India 2011 Table A-2, &ldquo;Decadal variation in population since 1901&rdquo;, in which
          the census office re-expressed the earlier censuses on the districts of 2011. Areas come
          from Census of India 2011 Table A-1. Census Trail copies these figures exactly; it never
          corrects them silently. The <a href="/sources">sources page</a> lists every file.
        </p>
      </Section>

      <Section id="kinds" title="Kinds of figure">
        <p>Every figure says what kind it is, on the map and in words:</p>
        <ul>
          <li>
            <strong>Census count</strong>: counted in that census for that area.
          </li>
          <li>
            <strong>Census figure on 2011 boundaries</strong>: an earlier census re-expressed by the
            census office on the districts of 2011.
          </li>
          <li>
            <strong>Census office estimate</strong>: a figure the census office estimated rather
            than counted (for example where no census was held). Drawn with dots on the map.
          </li>
          <li>
            <strong>Interpolated by this site</strong>: a value between two censuses, worked out by
            this site (see below). Never a census figure.
          </li>
        </ul>
        <p>
          Figures worked out from these (density, sex ratio, growth) say &ldquo;From census
          counts&rdquo; and so on. Hatching marks places with no figure: not counted, not
          comparable, or not enumerated.
        </p>
      </Section>

      <Section id="density" title="Density">
        <Formula>density = persons ÷ census area (km²)</Formula>
        <p>
          The area is the census&rsquo;s own, not the area of the shape drawn. Where the census
          counted only part of an area in a given year, density uses only the part counted, and the
          figure says so. For 2011, this site&rsquo;s densities equal the ones the census prints, to
          the census&rsquo;s rounding; the place panel shows both.
        </p>
      </Section>

      <Section id="sex-ratio" title="Sex ratio">
        <Formula>sex ratio = females ÷ males × 1,000</Formula>
      </Section>

      <Section id="growth" title="Growth">
        <Formula>growth = (persons now − persons before) ÷ persons before × 100</Formula>
        <p>
          &ldquo;Before&rdquo; is the previous census with a figure for the place. Usually that is
          ten years earlier; where a census was not held (Assam in 1981, Jammu and Kashmir in 1991)
          the interval is longer, and such growth is not coloured on the map&rsquo;s scale of
          ten-year changes. Growth per year is the constant yearly rate over the same interval:
        </p>
        <Formula>
          growth per year = ((persons now ÷ persons before) ^ (1 ÷ years) − 1) × 100
        </Formula>
        <p>
          Where the area the census covered changed between two censuses, the counts are not
          comparable, and this site shows the census office&rsquo;s own comparable growth figure
          instead.
        </p>
      </Section>

      <Section id="between" title="Years between censuses">
        <p>
          The timeline snaps to the census years. With &ldquo;Years between censuses&rdquo; on, it
          moves year by year, and values between two censuses are interpolated by this site at a
          constant rate of growth:
        </p>
        <Formula>P(t) = P₀ × (P₁ ÷ P₀) ^ ((t − t₀) ÷ (t₁ − t₀))</Formula>
        <ul>
          <li>
            Each place uses its own census years (some places were counted off the round year).
          </li>
          <li>Density and sex ratio are worked out from the interpolated counts.</li>
          <li>Growth shows the census interval that contains the year; it is not interpolated.</li>
          <li>
            Nothing is interpolated where the area counted changed, or where either census has no
            figure.
          </li>
          <li>
            Nothing is interpolated between 1911 and 1921, across the influenza pandemic of 1918, or
            between 1941 and 1951, across Partition in 1947: a smooth curve would hide what
            happened.
          </li>
          <li>Where a census was not held, the curve may bridge it, and the figure says so.</li>
        </ul>
      </Section>

      <Section id="compare" title="Comparing two censuses">
        <p>
          The change map shows the average change per year between the two censuses chosen, so that
          spans of any length can be compared on one scale; the total change, in people and per
          cent, goes with it. The sex ratio&rsquo;s change is shown per ten years. There is no
          change figure where either census has none for the place, or where the area counted
          changed in between.
        </p>
      </Section>

      <Section id="checks" title="Checks">
        <p>
          Before anything is published, automated checks run on the census tables and on what the
          map loads: that males and females add up to persons, that districts add up to their state
          and states to India, that recalculated growth matches the census&rsquo;s own, that every
          published figure decodes back exactly, that every shape is valid and keeps its area, and
          that no part of the drawn border is more than 4 km from the Survey of India&rsquo;s
          outline. Nothing is published unless every check passes or its finding is explained.
        </p>
      </Section>

      <Section id="boundaries" title="Boundaries">
        <p>
          District outlines are approximate. They come from a community map (DataMeet, CC BY 2.5
          India), not from the Survey of India, and some districts differ noticeably in shape and
          area from the census figures. No figure uses the area of a drawn shape. Areas India claims
          that the census did not count are hatched and never filled with values.
        </p>
        <p>
          In two places the community map did not show India&rsquo;s official border, and it is
          corrected with a copy of the Survey of India&rsquo;s outline. Kachchh now reaches the line
          in the middle of Sir Creek. Four pieces of Koch Bihar inside Bangladesh are left out: they
          were enclaves, which the two countries exchanged in 2015.
        </p>
        <p>
          The community map also draws four reefs near Lakshadweep as islands. They are under water
          except for a few small sandbanks where nobody lives, and the Survey&rsquo;s outline has no
          land there, so they are left out. The islands that remain are drawn with their reefs and
          lagoons, much larger than their land.
        </p>
      </Section>
    </ContentPage>
  );
}
