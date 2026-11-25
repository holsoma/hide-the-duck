import { AbsoluteFill, Img, useCurrentFrame } from "remotion";
import first from "./assets/original-014.jpg";
import revised from "../../app/site/assets/walkthrough/replacement-014.png";
import retained from "./assets/review-014.jpg";
import held from "./assets/review-022.jpg";
import originalBox from "./assets/sticker-original.jpg";
import finalBox from "./assets/sticker-revised.jpg";

type Panel = {src: string; label: string; width: number; height: number; box?: number[]};
const plates: Panel[][] = [
  [{src:first,label:"First batch · 014",width:768,height:768,box:[436,98,696,393]},
   {src:revised,label:"Replacement · 014",width:768,height:768,box:[473,520,526,557]}],
  [{src:retained,label:"Keep · 014",width:468,height:420,box:[182,174,288,248]},
   {src:held,label:"Withhold · 022",width:468,height:420,box:[176,180,292,242]}],
  [{src:originalBox,label:"Original B1",width:596,height:438},
   {src:finalBox,label:"Revised batch",width:596,height:438}],
];

// Each frame is a separately addressable photographic plate for the chapter reader.
export function BatchEvidence() {
  const panels = plates[useCurrentFrame()];
  return <AbsoluteFill style={{background:"#13221c",display:"grid",gridTemplateColumns:"1fr 1fr",gap:4}}>
    {panels.map(p => <div key={p.label} style={{position:"relative",overflow:"hidden"}}>
      <Img src={p.src} style={{width:"100%",height:"100%",objectFit:"cover"}}/>
      {p.box && <svg viewBox={`0 0 ${p.width} ${p.height}`} preserveAspectRatio="xMidYMid slice" style={{position:"absolute",inset:0,width:"100%",height:"100%"}}>
        <rect x={p.box[0]} y={p.box[1]} width={p.box[2]-p.box[0]} height={p.box[3]-p.box[1]} fill="none" stroke="#1affb0" strokeWidth={3} vectorEffect="non-scaling-stroke"/>
      </svg>}

    </div>)}
  </AbsoluteFill>;
}
