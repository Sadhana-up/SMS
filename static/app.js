const form = document.getElementById("ask-form");
const questionInput = document.getElementById("question");
const submitBtn = document.getElementById("submit");
const statusEl = document.getElementById("status");
const statusMessage = document.getElementById("status-message");
const statusProgress = document.getElementById("status-progress");
const barFill = document.getElementById("bar-fill");
const storyboardEl = document.getElementById("storyboard");
const lessonTitle = document.getElementById("lesson-title");
const scenesEl = document.getElementById("scenes");
const errorEl = document.getElementById("error");

let activeStream = null;
let activeJobId = null;

function setStatus(progress, message) {
  statusEl.hidden = false;
  barFill.style.width = `${progress}%`;
  statusProgress.textContent = `${progress}%`;
  statusMessage.textContent = message || "Working...";
}

function showError(message) {
  errorEl.hidden = false;
  errorEl.textContent = message;
}

function clearError() {
  errorEl.hidden = true;
  errorEl.textContent = "";
}

function closeStream() {
  if (activeStream) {
    activeStream.close();
    activeStream = null;
  }
}

function renderScene(scene, index) {
  const article = document.createElement("article");
  article.className = "scene";

  const top = document.createElement("div");
  top.className = "scene-top";

  const idx = document.createElement("span");
  idx.className = "scene-index";
  idx.textContent = String(index + 1).padStart(2, "0");

  const heading = document.createElement("span");
  heading.className = "scene-heading";
  heading.textContent = scene.heading;

  top.append(idx, heading);

  const narration = document.createElement("p");
  narration.className = "scene-narration";
  narration.textContent = scene.narration;

  const visual = document.createElement("div");
  visual.className = "scene-visual";

  const type = document.createElement("span");
  type.className = "chip type";
  type.textContent = scene.visual.type;
  visual.appendChild(type);

  const items = [...(scene.visual.elements || []), ...(scene.visual.bullets || [])];
  for (const item of items) {
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = item;
    visual.appendChild(chip);
  }

  article.append(top, narration, visual);
  return article;
}

function renderStoryboard(lesson) {
  lessonTitle.textContent = lesson.title;
  scenesEl.replaceChildren();
  lesson.scenes.forEach((scene, i) => scenesEl.appendChild(renderScene(scene, i)));
  storyboardEl.hidden = false;
}

function handleEvent(job) {
  setStatus(job.progress, job.message);

  if (job.status === "error") {
    showError(job.error || "The job failed. Please try again.");
    closeStream();
    submitBtn.disabled = false;
    return;
  }

  if (job.lesson) {
    renderStoryboard(job.lesson);
  }

  if (job.status === "storyboard_ready" || job.status === "done") {
    closeStream();
    submitBtn.disabled = false;
  }
}

function listenToJob(jobId) {
  closeStream();
  activeJobId = jobId;
  const stream = new EventSource(`/api/jobs/${jobId}/events`);
  activeStream = stream;

  stream.addEventListener("progress", (event) => {
    handleEvent(JSON.parse(event.data));
  });

  stream.onerror = () => {
    // EventSource auto-reconnects; stop it once the job is not active.
    if (activeJobId !== jobId) return;
  };
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = questionInput.value.trim();
  if (question.length < 3) return;

  closeStream();
  activeJobId = null;
  submitBtn.disabled = true;
  storyboardEl.hidden = true;
  scenesEl.replaceChildren();
  clearError();
  setStatus(0, "Submitting...");

  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });

    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.detail || `Request failed (${response.status})`);
    }

    const job = await response.json();
    handleEvent(job);
    listenToJob(job.id);
  } catch (err) {
    showError(err.message || "Could not reach the server.");
    submitBtn.disabled = false;
  }
});
