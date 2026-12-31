
import { generateLesson } from "./src/ai/gemini.js";
import { createLessonPrompt } from "./src/ai/prompt.js";
import { lessonSchema } from "./src/ai/schema.js";
import { writeFile } from "node:fs/promises";

const topic = "How does the Internet work?";
const audience = "School students";

const prompt = createLessonPrompt(topic, audience);

console.log("Generating lesson:", topic);

try {
  const lesson = await generateLesson(prompt, lessonSchema);

  await writeFile(
  new URL("./output/lesson.json", import.meta.url),
  JSON.stringify(lesson, null, 2),
  "utf-8"
    );

    console.log("\nLesson saved to output/lesson.json");

  console.log("\nGemini response:\n");
  console.log(JSON.stringify(lesson, null, 2));

} catch (error) {
  console.error("Lesson generation failed:", error);
}
