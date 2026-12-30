import { Composition } from "remotion";
import lesson from "../output/lesson.json";
import { LessonRenderer } from "./components/LessonRenderer";

const FPS = 30;

const totalDurationInFrames = lesson.scenes.reduce(
  (total, scene) => total + scene.duration_seconds * FPS,
  0
);

export const MyComposition = () => {
  return (
    <Composition
      id="MyComp"
      component={LessonVideo}
      durationInFrames={totalDurationInFrames}
      fps={FPS}
      width={1280}
      height={720}
    />
  );
};

const LessonVideo: React.FC = () => {
  return <LessonRenderer lesson={lesson} />;
};
