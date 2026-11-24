import type { ReactNode } from "react";
import { AbsoluteFill, Img, Series, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import bicycle from "../../app/site/assets/timeline/week8/bicycle-cam.jpg";
import pipe from "../../app/site/assets/timeline/week8/pipe-cam.jpg";
import poles from "../../app/site/assets/timeline/week8/poles-cam.jpg";
import leaves from "../../app/site/assets/timeline/week8/leaves-cam.jpg";
import block from "../../app/site/assets/timeline/week8/yellow-block.jpg";
import "./film.css";

function Slide({ title, note, footnote, children }: { title: string; note: string; footnote?: string; children: ReactNode }) {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const opacity = interpolate(frame, [0, fps / 3], [0.7, 1], { extrapolateRight: "clamp" });
  return <AbsoluteFill className="slide">
    <div className="mast">HIDE THE DUCK <span>B1 / WEEK 8</span></div>
    <h1>{title}</h1>
    <div className="evidence" style={{opacity}}>{children}</div>
    <p className="note">{note}</p>
    {footnote && <aside className="film-footnote">{footnote}</aside>}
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
    <Series.Sequence name="Two training goals" durationInFrames={8 * fps} premountFor={fps}>
      <Slide title="What should retraining improve?" note="These 80 labelled photos stand in for the latest field images. Misses and false alarms guide the next training batch.">
        <div className="goals">
          <div><Img src={block} alt="A block mistaken for a duck" /><p><strong>Raise fewer false alarms</strong><span>Leave duck lookalikes unboxed</span></p></div>
          <div><Img src={bicycle} alt="A partly hidden duck" /><p><strong>Find partly hidden ducks</strong><span>Detect real ducks even when objects cover them</span></p></div>
        </div>
      </Slide>
    </Series.Sequence>
    <Series.Sequence name="Inspect the false alarm" durationInFrames={8 * fps} premountFor={fps}>
      <Slide title="A block scored 0.987" note="Six false boxes appeared across three duck-free photos. This rounded yellow block drew the strongest one.">
        <Img className="block-photo" src={block} alt="B1's box on a rounded yellow block" />
        <div className="block-label"><span>Duck-free photo</span><strong>0 ducks</strong><span>Red box = B1 prediction</span></div>
      </Slide>
    </Series.Sequence>
    <Series.Sequence name="Two outcomes" durationInFrames={8 * fps} premountFor={fps}>
      <Slide title="When does B1 miss a duck?" note="B1 needs a score of 0.25 to report a duck. The cyan box marks the human label.">
        <Specimen image={bicycle} label="Bicycle" score="0.133" outcome="Missed" />
        <Specimen image={pipe} label="Pipe" score="0.703" outcome="Detected" />
      </Slide>
    </Series.Sequence>
    <Series.Sequence name="Read the heatmap" durationInFrames={8 * fps} premountFor={fps}>
      <Slide title="Both misses lit up" note="Grad-CAM peaked on the duck in both misses and seven of eight hits. Each map has its own colour scale.">
        <Specimen image={poles} label="Poles" score="0.114" outcome="Missed" />
        <Specimen image={leaves} label="Leaves" score="0.625" outcome="Detected" />
      </Slide>
    </Series.Sequence>
    <Series.Sequence name="Mask a clear duck" durationInFrames={10 * fps} premountFor={fps}>
      <Slide title="Does B1 need the head?" note="When each patch matched the area's average colour, all ten ducks stayed detectable in every position.">
        <div className="masks">
          <strong>Detections after masking ten clear photos</strong>
          {[["Head", 9], ["Body", 4], ["Background", 10]].map(([region, count]) =>
            <div className="mask-row" key={region}>
              <span>{region}</span><div className="bar"><i style={{width: String(Number(count) * 10) + "%"}} /></div><b>{count}/10</b>
            </div>)}
          <small>Same grey square size on each photo</small>
        </div>
      </Slide>
    </Series.Sequence>
    <Series.Sequence name="Choose the training images" durationInFrames={12 * fps} premountFor={fps}>
      <Slide title="Train on duck lookalikes" note="Count false alarms on fresh real scenes. Check that ordinary and partly hidden ducks are still detected."
        footnote="Field note · B1 found 6 of 7 digitally recoloured blue ducks in one setup. A new toy colour can change what a deployed detector needs to recognise.">
        <div className="batch"><span>In both batches</span><b>25 shared images</b><p>20 with ducks + 5 ordinary duck-free scenes</p></div>
        <div className="batch"><span>Vary the final 15</span><b>15 duck-free scenes</b><p>General scenes in one batch, lookalikes in the other</p></div>
      </Slide>
    </Series.Sequence>
  </Series></AbsoluteFill>;
}
