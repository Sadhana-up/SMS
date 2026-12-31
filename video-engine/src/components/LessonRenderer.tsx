//It takes the lesson from lesson.json and renders it as a video using Remotion
import { AbsoluteFill, Sequence } from "remotion";
import { ElementRenderer } from "./ElementRenderer";

type LessonElement = {
  type: "text" | "underline" | "arrow" | "circle" | "rectangle";
  content: string;
  animation: "write" | "draw" | "fade_in";
  x: number;
  y: number;
  width: number;
  height: number;
};

type Scene = {
  heading: string;
  explanation: string;
  duration_seconds: number;
  elements: LessonElement[];
};

export type Lesson = {
  title: string;
  topic: string;
  audience: string;
  scenes: Scene[];
};

type Props = {
  lesson: Lesson;
};

const FPS = 30;

//LessonRenderer component receives a lesson object through..--|

export const LessonRenderer: React.FC<Props> = ({ lesson }) => {
  let currentFrame = 0;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#14213D",
        color: "white",
        fontFamily: "Arial, sans-serif",
      }}
      from={24}
    >
      {lesson.scenes.map((scene, sceneIndex) => {
        const duration = scene.duration_seconds * FPS;
        const from = currentFrame;

        currentFrame += duration;

        return (
          <Sequence
            key={sceneIndex}
            from={from}
            durationInFrames={duration}
          >
            <AbsoluteFill>
              {/* Scene heading */}
              <div
                style={{
                  position: "absolute",
                  top: "3%",
                  left: "5%",
                  fontSize: 22,
                  color: "#FACC15",
                }}
              >
                {scene.heading}
              </div>

              {/* Render individual visual elements */}
              {scene.elements.map((element, elementIndex) => {
                const startFrame = elementIndex * 15;

                return (
                  <Sequence
                    key={elementIndex}
                    from={startFrame}
                    durationInFrames={Math.max(
                      1,
                      duration - startFrame
                    )}
                  >
                    <ElementRenderer
                      element={element}
                      durationInFrames={duration - startFrame}
                    />
                  </Sequence>
                );
              })}

              {/* Scene explanation */}
              <div
                style={{
                  position: "absolute",
                  bottom: "4%",
                  left: "5%",
                  width: "90%",
                  fontSize: 20,
                  textAlign: "center",
                  color: "#E5E7EB",
                }}
              >
                {scene.explanation}
              </div>
            </AbsoluteFill>
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
