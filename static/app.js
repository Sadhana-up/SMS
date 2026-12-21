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
const researchEl = document.getElementById("research");
const researchBody = document.getElementById("research-body");
const errorEl = document.getElementById("error");

const authView = document.getElementById("auth-view");
const appView = document.getElementById("app-view");
const tabSignIn = document.getElementById("tab-sign-in");
const tabSignUp = document.getElementById("tab-sign-up");
const signInForm = document.getElementById("sign-in-form");
const signUpForm = document.getElementById("sign-up-form");
const signinEmail = document.getElementById("signin-email");
const signinPassword = document.getElementById("signin-password");
const signinError = document.getElementById("signin-error");
const signinSubmit = document.getElementById("signin-submit");
const signupName = document.getElementById("signup-name");
const signupEmail = document.getElementById("signup-email");
const signupPassword = document.getElementById("signup-password");
const signupError = document.getElementById("signup-error");
const signupSubmit = document.getElementById("signup-submit");
const authNotice = document.getElementById("auth-notice");
const userAvatar = document.getElementById("user-avatar");
const userName = document.getElementById("user-name");
const userEmail = document.getElementById("user-email");
const signOutBtn = document.getElementById("signout-btn");

const AUTH_ERROR_MESSAGES = {
  google_not_configured:
    "Google sign-in is not configured yet. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env.",
  google_denied: "Google sign-in was cancelled.",
  google_state: "Google sign-in expired. Please try again.",
  google_failed: "Google sign-in failed. Please try again.",
  google_email_unverified:
    "Your Google email address must be verified to sign in.",
  google_account_exists:
    "An account with this email already exists. Sign in with your email and password instead.",
};

let activeStream = null;
let activeJobId = null;
let currentUser = null;

function showAuthView() {
  authView.hidden = false;
  appView.hidden = true;
}

function showAppView() {
  authView.hidden = true;
  appView.hidden = false;
}

function showAuthNotice(message) {
  authNotice.hidden = false;
  authNotice.textContent = message;
}

function clearAuthNotice() {
  authNotice.hidden = true;
  authNotice.textContent = "";
}

function showFormError(el, message) {
  el.hidden = false;
  el.textContent = message;
}

function clearFormError(el) {
  el.hidden = true;
  el.textContent = "";
}

function switchAuthTab(mode) {
  const isSignIn = mode === "sign-in";
  tabSignIn.classList.toggle("is-active", isSignIn);
  tabSignUp.classList.toggle("is-active", !isSignIn);
  tabSignIn.setAttribute("aria-selected", String(isSignIn));
  tabSignUp.setAttribute("aria-selected", String(!isSignIn));
  signInForm.hidden = !isSignIn;
  signUpForm.hidden = isSignIn;
  clearFormError(signinError);
  clearFormError(signupError);
}

function setUser(user) {
  currentUser = user;
  if (!user) {
    userName.textContent = "";
    userEmail.textContent = "";
    userAvatar.textContent = "";
    return;
  }
  const displayName = user.name || user.email || "";
  userName.textContent = displayName;
  userEmail.textContent = user.email || "";
  userAvatar.textContent = (displayName.trim()[0] || "?").toUpperCase();
}

function resetAppState() {
  closeStream();
  activeJobId = null;
  submitBtn.disabled = false;
  statusEl.hidden = true;
  storyboardEl.hidden = true;
  scenesEl.replaceChildren();
  researchEl.hidden = true;
  researchBody.replaceChildren();
  clearError();
}

function enterApp(user) {
  clearAuthNotice();
  clearFormError(signinError);
  clearFormError(signupError);
  setUser(user);
  showAppView();
}

async function readJson(response) {
  try {
    return await response.json();
  } catch {
    return {};
  }
}

function detailMessage(body, fallback) {
  if (body && typeof body.detail === "string") return body.detail;
  if (body && Array.isArray(body.detail)) {
    const text = body.detail
      .map((item) => (item && item.msg) || "")
      .filter(Boolean)
      .join(" ");
    if (text) return text;
  }
  return fallback;
}

function handleAuthErrorParam() {
  const params = new URLSearchParams(window.location.search);
  const code = params.get("auth_error");
  if (!code) return;
  showAuthNotice(
    AUTH_ERROR_MESSAGES[code] || "Sign-in failed. Please try again.",
  );
  params.delete("auth_error");
  const query = params.toString();
  const nextUrl = `${window.location.pathname}${query ? `?${query}` : ""}`;
  window.history.replaceState({}, "", nextUrl);
}

async function loadSession() {
  handleAuthErrorParam();
  try {
    const response = await fetch("/api/auth/me");
    if (response.ok) {
      const body = await readJson(response);
      if (body.user) {
        enterApp(body.user);
        return;
      }
    }
  } catch {
    // Fall through to the auth view.
  }
  showAuthView();
}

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

function parseResearch(text) {
  const explanationMarker = "EXPLANATION:";
  const narrationMarker = "NARRATION:";
  const expIdx = text.indexOf(explanationMarker);
  const narrIdx = text.indexOf(narrationMarker);

  if (expIdx === -1 || narrIdx === -1 || narrIdx < expIdx) {
    return { explanation: text.trim(), narration: "" };
  }

  const explanation = text
    .slice(expIdx + explanationMarker.length, narrIdx)
    .trim();
  const narration = text.slice(narrIdx + narrationMarker.length).trim();
  return { explanation, narration };
}

function researchBlock(label, body, className) {
  const block = document.createElement("div");
  block.className = `research-block${className ? ` ${className}` : ""}`;

  const labelEl = document.createElement("span");
  labelEl.className = "research-label";
  labelEl.textContent = label;

  const textEl = document.createElement("p");
  textEl.textContent = body;

  block.append(labelEl, textEl);
  return block;
}

function renderResearch(text) {
  if (!text) return;

  const { explanation, narration } = parseResearch(text);
  researchBody.replaceChildren();
  researchBody.appendChild(researchBlock("Explanation", explanation));
  if (narration) {
    researchBody.appendChild(researchBlock("Narration", narration, "narration"));
  }
  researchEl.hidden = false;
}

function handleEvent(job) {
  setStatus(job.progress, job.message);

  if (job.status === "error") {
    showError(job.error || "The job failed. Please try again.");
    closeStream();
    submitBtn.disabled = false;
    return;
  }

  if (job.research) {
    renderResearch(job.research);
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
  researchEl.hidden = true;
  researchBody.replaceChildren();
  clearError();
  setStatus(0, "Submitting...");

  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });

    if (response.status === 401) {
      setUser(null);
      resetAppState();
      showAuthView();
      showAuthNotice("Your session expired. Please sign in again.");
      return;
    }

    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(detailMessage(body, `Request failed (${response.status})`));
    }

    const job = await response.json();
    handleEvent(job);
    listenToJob(job.id);
  } catch (err) {
    showError(err.message || "Could not reach the server.");
    submitBtn.disabled = false;
  }
});

tabSignIn.addEventListener("click", () => switchAuthTab("sign-in"));
tabSignUp.addEventListener("click", () => switchAuthTab("sign-up"));

signInForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFormError(signinError);
  clearAuthNotice();
  const email = signinEmail.value.trim();
  const password = signinPassword.value;
  if (!email || !password) {
    showFormError(signinError, "Enter your email and password.");
    return;
  }

  signinSubmit.disabled = true;
  signinSubmit.textContent = "Signing in…";
  try {
    const response = await fetch("/api/auth/sign-in", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    const body = await readJson(response);
    if (!response.ok) {
      showFormError(
        signinError,
        detailMessage(body, "Invalid email or password."),
      );
      return;
    }
    signInForm.reset();
    enterApp(body.user);
  } catch {
    showFormError(signinError, "Could not reach the server. Please try again.");
  } finally {
    signinSubmit.disabled = false;
    signinSubmit.textContent = "Sign in";
  }
});

signUpForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFormError(signupError);
  clearAuthNotice();
  const name = signupName.value.trim();
  const email = signupEmail.value.trim();
  const password = signupPassword.value;
  if (!name) {
    showFormError(signupError, "Enter your name.");
    return;
  }
  if (!email) {
    showFormError(signupError, "Enter your email address.");
    return;
  }
  if (password.length < 8) {
    showFormError(signupError, "Password must be at least 8 characters.");
    return;
  }

  signupSubmit.disabled = true;
  signupSubmit.textContent = "Creating account…";
  try {
    const response = await fetch("/api/auth/sign-up", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, email, password }),
    });
    const body = await readJson(response);
    if (!response.ok) {
      showFormError(
        signupError,
        detailMessage(body, "Could not create your account. Please try again."),
      );
      return;
    }
    signUpForm.reset();
    enterApp(body.user);
  } catch {
    showFormError(signupError, "Could not reach the server. Please try again.");
  } finally {
    signupSubmit.disabled = false;
    signupSubmit.textContent = "Create account";
  }
});

signOutBtn.addEventListener("click", async () => {
  signOutBtn.disabled = true;
  try {
    await fetch("/api/auth/sign-out", { method: "POST" });
  } catch {
    // Clear the local view even if the request fails.
  }
  signOutBtn.disabled = false;
  setUser(null);
  resetAppState();
  clearAuthNotice();
  switchAuthTab("sign-in");
  showAuthView();
});

loadSession();
