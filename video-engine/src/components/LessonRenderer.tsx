
import { AbsoluteFill, Sequence } from "remotion";

type Scene = {
  heading: string;
  explanation: string;
  duration_seconds: number;
};

type Lesson = {
  title: string;
  topic: string;
  audience: string;
  scenes: Scene[];
};

type Props = {
  lesson: Lesson;
};

export const LessonRenderer: React.FC<Props> = ({ lesson }) => {
  let currentFrame = 0;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#14213D",
        color: "white",
      }}
    >
      {lesson.scenes.map((scene, index) => {
        const duration = scene.duration_seconds * 30;
        const from = currentFrame;

        currentFrame += duration;

        return (
          <Sequence
            key={index}
            from={from}
            durationInFrames={duration}
          >
            <AbsoluteFill
              style={{
                justifyContent: "center",
                alignItems: "center",
                padding: 60,
              }}
            >
              <h1>{scene.heading}</h1>

              <p
                style={{
                  fontSize: 30,
                  textAlign: "center",
                }}
              >
                {scene.explanation}
              </p>
            </AbsoluteFill>
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
