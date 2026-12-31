
import { writeFile } from "node:fs/promises";

import { generateLesson } from "./src/ai/gemini.js";
import { createLessonPrompt } from "./src/ai/prompt.js";
import { lessonSchema } from "./src/ai/schema.js";

// Read the topic from the terminal
const topic = process.argv.slice(2).join(" ").trim();

if (!topic) {
  console.error("Please provide a lesson topic.");
  process.exit(1);
}

const audience = "School students";

async function main() {
  try {
    console.log(`Generating lesson: ${topic}`);

    const prompt = createLessonPrompt(topic, audience);

    const lesson = await generateLesson(prompt, lessonSchema);

    await writeFile(
      new URL("./output/lesson.json", import.meta.url),
      JSON.stringify(lesson, null, 2),
      "utf-8"
    );

    console.log("Lesson successfully saved to output/lesson.json");
  } catch (error) {
    console.error("Lesson generation failed:", error);
    process.exitCode = 1;
  }
}

main();
