
export function createLessonPrompt(topic, audience = "School students") {
  return `
You are an expert educational content creator.

Your job is to create an engaging educational video lesson.

STUDENT'S TOPIC:
${topic}

TARGET AUDIENCE:
${audience}

INSTRUCTIONS:

1. Explain the topic accurately using simple language.
2. Organize the lesson into a logical sequence of scenes.
3. Start with an interesting introduction.
4. Explain the important concepts step by step.
5. Use short, clear explanations suitable for educational videos.
6. Make each scene visually engaging.
7. Suggest suitable whiteboard elements for each scene.
8. Highlight important concepts using underlines, circles, arrows, or rectangles where appropriate.
9. Do not invent facts.
10. Make the lesson educational, engaging, and easy to understand.

VIDEO GUIDELINES:

- Create approximately 4 to 6 scenes.
- Each scene should take around 8 to 15 seconds.
- Use only supported element types:
  text, underline, arrow, circle, rectangle.
- Use only supported animations:
  write, draw, fade_in.
- Position elements using percentages from 0 to 100.
- Keep elements within the video frame.
- Avoid overcrowding scenes.
- Include enough content to explain the topic properly.

Generate the lesson according to the provided JSON schema.
`;
}
