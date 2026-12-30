
import { interpolate, useCurrentFrame } from "remotion";

type Element = {
  type: "text" | "underline" | "arrow" | "circle" | "rectangle";
  content: string;
  animation: "write" | "draw" | "fade_in";
  x: number;
  y: number;
  width: number;
  height: number;
};

type Props = {
  element: Element;
  durationInFrames: number;
};

export const ElementRenderer: React.FC<Props> = ({
  element,
  durationInFrames,
}) => {
  const frame = useCurrentFrame();

  const progress = interpolate(
    frame,
    [0, Math.min(45, durationInFrames)],
    [0, 1],
    {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    }
  );

  const fadeOpacity = interpolate(
    frame,
    [0, 15],
    [0, 1],
    {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    }
  );

  const position: React.CSSProperties = {
    position: "absolute",
    left: `${element.x}%`,
    top: `${element.y}%`,
    width: `${element.width}%`,
    height: `${element.height}%`,
  };

  // Text with simulated handwriting effect
  if (element.type === "text") {
    const isWriting = element.animation === "write";

    return (
      <div
        style={{
          ...position,
          color: "white",
          fontSize: 36,
          fontWeight: "bold",
          overflow: "visible",
          whiteSpace: "nowrap",
          opacity: isWriting ? 1 : fadeOpacity,
          clipPath: isWriting
            ? `inset(0 ${(1 - progress) * 100}% 0 0)`
            : "none",
        }}
      >
        {element.content}

        {isWriting && progress < 1 && (
          <span
            style={{
              position: "absolute",
              left: `${progress * 100}%`,
              top: 0,
              color: "#FACC15",
              fontSize: 32,
            }}
          >
            ✎
          </span>
        )}
      </div>
    );
  }

  // Underline, circle and rectangle
  if (
    element.type === "underline" ||
    element.type === "circle" ||
    element.type === "rectangle"
  ) {
    const isCircle = element.type === "circle";
    const isUnderline = element.type === "underline";

    return (
      <div
        style={{
          ...position,
          boxSizing: "border-box",
          border: isUnderline ? "none" : "3px solid #FACC15",
          borderRadius: isCircle ? "50%" : 0,
          backgroundColor: isUnderline ? "#FACC15" : "transparent",
          transform: `scale(${element.animation === "draw" ? progress : 1})`,
          transformOrigin: "center",
          opacity: element.animation === "draw" ? 1 : fadeOpacity,
        }}
      />
    );
  }

  // Arrow drawing
  if (element.type === "arrow") {
    return (
      <svg
        style={position}
        viewBox="0 0 100 30"
      >
        <line
          x1="0"
          y1="15"
          x2={progress * 85}
          y2="15"
          stroke="#FACC15"
          strokeWidth="3"
        />

        {progress > 0.9 && (
          <polygon
            points="85,5 100,15 85,25"
            fill="#FACC15"
          />
        )}
      </svg>
    );
  }

  return null;
};
