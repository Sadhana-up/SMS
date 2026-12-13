
import { Type } from "@google/genai";

export const lessonSchema = {
  type: Type.OBJECT,

  properties: {
    title: {
      type: Type.STRING,
      description: "The title of the educational lesson."
    },

    topic: {
      type: Type.STRING,
      description: "The main subject being explained."
    },

    audience: {
      type: Type.STRING,
      description: "The intended learners."
    },

    scenes: {
      type: Type.ARRAY,
      description: "The ordered scenes of the educational video.",

      items: {
        type: Type.OBJECT,

        properties: {
          heading: {
            type: Type.STRING
          },

          explanation: {
            type: Type.STRING
          },

          duration_seconds: {
            type: Type.INTEGER
          },

          elements: {
            type: Type.ARRAY,

            items: {
              type: Type.OBJECT,

              properties: {
                type: {
                  type: Type.STRING,
                  enum: [
                    "text",
                    "underline",
                    "arrow",
                    "circle",
                    "rectangle"
                  ]
                },

                content: {
                  type: Type.STRING
                },

                animation: {
                  type: Type.STRING,
                  enum: ["write", "draw", "fade_in"]
                },

                x: {
                  type: Type.NUMBER
                },

                y: {
                  type: Type.NUMBER
                },

                width: {
                  type: Type.NUMBER
                },

                height: {
                  type: Type.NUMBER
                }
              },

              required: [
                "type",
                "content",
                "animation",
                "x",
                "y",
                "width",
                "height"
              ]
            }
          }
        },

        required: [
          "heading",
          "explanation",
          "duration_seconds",
          "elements"
        ]
      }
    }
  },

  required: ["title", "topic", "audience", "scenes"]
};
