
import { generateLesson } from "./src/ai/gemini.js";
import { createLessonPrompt } from "./src/ai/prompt.js";
import { lessonSchema } from "./src/ai/schema.js";

import fs from "node:fs/promises";

const topic = process.argv.slice(2).join(" ");

if (!topic) {
  console.log('Usage: node generate-lesson.js "Your topic"');
  process.exit(1);
}

async function main() {
  try {
    console.log(`Generating lesson: ${topic}`);

    const prompt = createLessonPrompt(topic);

    const lesson = await generateLesson(prompt, lessonSchema);

    // Basic validation
    if (
      !lesson.title ||
      !lesson.topic ||
      !Array.isArray(lesson.scenes) ||
      lesson.scenes.length === 0
    ) {
      throw new Error("Generated lesson has an invalid structure.");
    }

    await fs.mkdir("output", { recursive: true });

    await fs.writeFile(
      "output/lesson.json",
      JSON.stringify(lesson, null, 2),
      "utf-8"
    );

    console.log("\nLesson generated successfully!");
    console.log("Saved to: output/lesson.json");
  } catch (error) {
    console.error("\nLesson generation failed:");
    console.error(error.message);
  }
}

main();
