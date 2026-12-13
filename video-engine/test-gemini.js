
import { generateText } from "./src/ai/gemini.js";

const prompt = "Explain what a cow is in three simple sentences for a school student.";

console.log("Prompt:", prompt);

const result = await generateText(prompt);

console.log("\nGemini response:\n");
console.log(result);
