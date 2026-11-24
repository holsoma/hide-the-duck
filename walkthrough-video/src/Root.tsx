import { Composition } from "remotion";
import { DiagnosticFilm } from "./DiagnosticFilm";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition id="B1-Diagnosis" component={DiagnosticFilm} width={1080} height={600}
      fps={24} durationInFrames={54 * 24} />
  );
};
