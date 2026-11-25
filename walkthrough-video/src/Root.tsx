import { Composition } from "remotion";
import { DiagnosticFilm } from "./DiagnosticFilm";
import { BatchEvidence } from "./BatchEvidence";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition id="B1-Diagnosis" component={DiagnosticFilm} width={1080} height={600}
        fps={24} durationInFrames={1152} />
      <Composition id="B1-Batch-Evidence" component={BatchEvidence} width={1184} height={510}
        fps={1} durationInFrames={3} />
    </>
  );
};
