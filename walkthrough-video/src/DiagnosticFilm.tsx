import type { ReactNode } from "react";
import { AbsoluteFill, Html5Audio, Img, Series, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import bicycle from "../../app/site/assets/timeline/week8/bicycle-cam.jpg";
import pipe from "../../app/site/assets/timeline/week8/pipe-cam.jpg";
import poles from "../../app/site/assets/timeline/week8/poles-cam.jpg";
import leaves from "../../app/site/assets/timeline/week8/leaves-cam.jpg";
import block from "../../app/site/assets/timeline/week8/yellow-block.jpg";
import headMask from "./assets/cg02-head-mask.jpg";
import bodyMask from "./assets/cg02-body-mask.jpg";
import backgroundMask from "./assets/cg02-context-mask.jpg";
import "./film.css";

function Slide({ title, note, children }: { title: string; note: string; children: ReactNode }) {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const opacity = interpolate(frame, [0, fps / 3], [0.7, 1], { extrapolateRight: "clamp" });
  return <AbsoluteFill className="slide">
    <h1>{title}</h1>
    <div className="evidence" style={{opacity}}>{children}</div>
    <p className="note">{note}</p>
  </AbsoluteFill>;
}

function Specimen({ image, label, score, outcome }: {
  image: string; label: string; score: string; outcome: "Missed" | "Detected";
}) {
  return <figure className="specimen">
    <Img src={image} alt={label} />
    <figcaption><span>{label}</span><strong>{score}</strong><small>{outcome}</small></figcaption>
  </figure>;
}

export function DiagnosticFilm() {
  const {fps} = useVideoConfig();
  return <AbsoluteFill style={{backgroundColor: "#14241d"}}><Series>
    <Series.Sequence name="Find recurring errors" durationInFrames={5.5 * fps} premountFor={fps}>
      <Slide title="Which errors recur?" note="Diagnostic set · 80 labelled field photos">
        <div className="goals">
          <div><Img src={block} alt="A block mistaken for a duck" /><p><strong>False alarms</strong><span>Which objects does B1 mistake for ducks?</span></p></div>
          <div><Img src={bicycle} alt="A partly hidden duck" /><p><strong>Missed ducks</strong><span>Which ducks does B1 miss across different setups?</span></p></div>
        </div>
      </Slide>
    </Series.Sequence>
    <Series.Sequence name="Inspect the false alarm" durationInFrames={5 * fps} premountFor={fps}>
      <Slide title="A block scored 0.987" note="Six false boxes across three duck-free photos">
        <Img className="block-photo" src={block} alt="B1's box on a rounded yellow block" />
        <div className="block-label"><span>Duck-free photo</span><strong>0 ducks</strong><span>Red box = B1 prediction</span></div>
      </Slide>
    </Series.Sequence>
    <Series.Sequence name="Two outcomes" durationInFrames={5.5 * fps} premountFor={fps}>
      <Slide title="When does B1 miss a duck?" note="Reporting threshold · 0.25     /     Cyan box · human label">
        <Specimen image={bicycle} label="Bicycle" score="0.133" outcome="Missed" />
        <Specimen image={pipe} label="Pipe" score="0.703" outcome="Detected" />
      </Slide>
    </Series.Sequence>
    <Series.Sequence name="Read the heatmap" durationInFrames={7.5 * fps} premountFor={fps}>
      <Slide title="Where did Grad-CAM peak?" note="Peak inside the label · 2 of 2 misses and 7 of 8 detections. Each map has its own scale.">
        <Specimen image={poles} label="Poles" score="0.114" outcome="Missed" />
        <Specimen image={leaves} label="Leaves" score="0.625" outcome="Detected" />
      </Slide>
    </Series.Sequence>
    <Series.Sequence name="Mask a clear duck" durationInFrames={12.5 * fps} premountFor={fps}>
      <Slide title="Does B1 need the head?" note="When the square matched the average colour underneath, B1 found all ten ducks in every position.">
        <div className="masks">
          <p>B1 found all 10 ducks. We tested each photo again with one grey square at a time.</p>
          <div className="mask-examples">
            {[
              {image:headMask, label:"On the head", found:9},
              {image:bodyMask, label:"On the body", found:4},
              {image:backgroundMask, label:"Beside the duck", found:10},
            ].map(({image, label, found}) => (
              <figure key={label}>
                <Img src={image} alt={`Grey square ${label.toLowerCase()}`} />
                <figcaption>{label}<strong>{found} of 10 found</strong></figcaption>
              </figure>
            ))}
          </div>
        </div>
      </Slide>
    </Series.Sequence>
  </Series>
    <Html5Audio src={staticFile("b1-narration.flac")} name="Presenter narration" />
  </AbsoluteFill>;
}
