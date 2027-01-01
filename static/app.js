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
const questionEcho = document.getElementById("question-echo");
const chatWelcome = document.getElementById("chat-welcome");
const authTitle = document.getElementById("auth-title");
const authSubtitle = document.getElementById("auth-subtitle");

const landingView = document.getElementById("landing-view");
const authView = document.getElementById("auth-view");
const appView = document.getElementById("app-view");
const authTabs = document.getElementById("auth-tabs");
const tabSignIn = document.getElementById("tab-sign-in");
const tabSignUp = document.getElementById("tab-sign-up");
const signInForm = document.getElementById("sign-in-form");
const signUpForm = document.getElementById("sign-up-form");
const forgotForm = document.getElementById("forgot-form");
const resetForm = document.getElementById("reset-form");
const authDivider = document.getElementById("auth-divider");
const googleBtn = document.getElementById("google-btn");
const signinEmail = document.getElementById("signin-email");
const signinPassword = document.getElementById("signin-password");
const signinRemember = document.getElementById("signin-remember");
const signinError = document.getElementById("signin-error");
const signinSubmit = document.getElementById("signin-submit");
const forgotLink = document.getElementById("forgot-link");
const signupName = document.getElementById("signup-name");
const signupEmail = document.getElementById("signup-email");
const signupPassword = document.getElementById("signup-password");
const signupRemember = document.getElementById("signup-remember");
const signupError = document.getElementById("signup-error");
const signupSubmit = document.getElementById("signup-submit");
const forgotEmail = document.getElementById("forgot-email");
const forgotError = document.getElementById("forgot-error");
const forgotSuccess = document.getElementById("forgot-success");
const forgotSubmit = document.getElementById("forgot-submit");
const forgotBack = document.getElementById("forgot-back");
const resetPassword = document.getElementById("reset-password");
const resetConfirm = document.getElementById("reset-confirm");
const resetError = document.getElementById("reset-error");
const resetSubmit = document.getElementById("reset-submit");
const resetBack = document.getElementById("reset-back");
const authNotice = document.getElementById("auth-notice");

const userAvatar = document.getElementById("user-avatar");
const userName = document.getElementById("user-name");
const userEmail = document.getElementById("user-email");
const accountBtn = document.getElementById("account-btn");
const signOutBtn = document.getElementById("signout-btn");
const appNotice = document.getElementById("app-notice");
const verifyBanner = document.getElementById("verify-banner");
const resendVerifyBtn = document.getElementById("resend-verify-btn");
const verifyMessage = document.getElementById("verify-message");
const accountPanel = document.getElementById("account-panel");
const accountClose = document.getElementById("account-close");
const profileForm = document.getElementById("profile-form");
const profileName = document.getElementById("profile-name");
const profileEmail = document.getElementById("profile-email");
const profilePassword = document.getElementById("profile-password");
const profileMessage = document.getElementById("profile-message");
const profileSubmit = document.getElementById("profile-submit");
const passwordForm = document.getElementById("password-form");
const currentPassword = document.getElementById("current-password");
const newPassword = document.getElementById("new-password");
const passwordMessage = document.getElementById("password-message");
const passwordSubmit = document.getElementById("password-submit");
const googleLinkStatus = document.getElementById("google-link-status");
const connectGoogle = document.getElementById("connect-google");
const signOutAllBtn = document.getElementById("signout-all-btn");
const deleteForm = document.getElementById("delete-form");
const deletePassword = document.getElementById("delete-password");
const deleteEmail = document.getElementById("delete-email");
const deleteConfirm = document.getElementById("delete-confirm");
const deleteMessage = document.getElementById("delete-message");
const deleteAccountBtn = document.getElementById("delete-account-btn");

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
  google_link_requires_signin:
    "Sign in with your email and password first, then connect Google from Account settings.",
  google_email_mismatch:
    "The Google account email must match your account email to connect it.",
  google_already_linked_other:
    "That Google account is connected to a different user.",
  verify_failed: "This verification link is invalid or has expired.",
};

const NOTICE_MESSAGES = {
  email_verified: "Your email address is verified.",
  google_linked: "Google account connected. You can now sign in with Google.",
  password_reset: "Password updated. Sign in with your new password.",
};

const AUTH_HEADINGS = {
  "sign-in": ["Welcome back", "Sign in to continue your conversations."],
  "sign-up": ["Create your account", "Start turning questions into clear visual explainers."],
  forgot: ["Reset your password", "Enter your email and we'll send a secure link."],
  reset: ["Choose a new password", "Pick something safe and easy to remember."],
};

let activeStream = null;
let activeJobId = null;
let currentUser = null;
let resetToken = null;

function showLandingView() {
  landingView.hidden = false;
  authView.hidden = true;
  appView.hidden = true;
}

function showAuthView() {
  landingView.hidden = true;
  authView.hidden = false;
  appView.hidden = true;
}

function showAppView() {
  landingView.hidden = true;
  authView.hidden = true;
  appView.hidden = false;
}

function setMessage(el, message, isError) {
  if (!message) {
    el.hidden = true;
    el.textContent = "";
    return;
  }
  el.hidden = false;
  el.textContent = message;
  el.className = isError ? "form-error" : "form-message";
}

function showAuthNotice(message, isSuccess = false) {
  authNotice.hidden = false;
  authNotice.textContent = message;
  authNotice.classList.toggle("is-success", isSuccess);
}

function clearAuthNotice() {
  authNotice.hidden = true;
  authNotice.textContent = "";
  authNotice.classList.remove("is-success");
}

function showAppNotice(message, isError = false) {
  appNotice.hidden = false;
  appNotice.textContent = message;
  appNotice.classList.toggle("is-success", !isError);
}

function clearAppNotice() {
  appNotice.hidden = true;
  appNotice.textContent = "";
  appNotice.classList.remove("is-success");
}

function showFormError(el, message) {
  setMessage(el, message, true);
}

function clearFormError(el) {
  setMessage(el, "", false);
}

function setUser(user) {
  currentUser = user;
  document.querySelectorAll(".guest-only").forEach((el) => {
    el.hidden = Boolean(user);
  });
  document.querySelectorAll(".user-only").forEach((el) => {
    el.hidden = !user;
  });
  if (!user) {
    userName.textContent = "";
    userEmail.textContent = "";
    userAvatar.replaceChildren();
    userAvatar.classList.remove("has-image");
    verifyBanner.hidden = true;
    verifyMessage.hidden = true;
    accountPanel.hidden = true;
    questionInput.disabled = false;
    submitBtn.disabled = false;
    return;
  }
  const displayName = user.name || user.email || "";
  userName.textContent = displayName;
  userEmail.textContent = user.email || "";

  userAvatar.replaceChildren();
  if (user.image) {
    const img = document.createElement("img");
    img.src = user.image;
    img.alt = "";
    img.referrerPolicy = "no-referrer";
    userAvatar.appendChild(img);
    userAvatar.classList.add("has-image");
  } else {
    userAvatar.classList.remove("has-image");
    userAvatar.textContent = (displayName.trim()[0] || "?").toUpperCase();
  }

  verifyBanner.hidden = Boolean(user.email_verified);
  verifyMessage.hidden = true;
  questionInput.disabled = !user.email_verified;
  submitBtn.disabled = !user.email_verified;

  if (!accountPanel.hidden) {
    populateAccountPanel();
  }
}

function resetAppState() {
  closeStream();
  activeJobId = null;
  submitBtn.disabled = Boolean(currentUser && !currentUser.email_verified);
  statusEl.hidden = true;
  storyboardEl.hidden = true;
  scenesEl.replaceChildren();
  researchEl.hidden = true;
  researchBody.replaceChildren();
  questionEcho.hidden = true;
  questionEcho.textContent = "";
  chatWelcome.hidden = false;
  clearError();
  clearAppNotice();
}

function enterApp(user) {
  clearAuthNotice();
  clearAppNotice();
  clearFormError(signinError);
  clearFormError(signupError);
  clearFormError(forgotError);
  clearFormError(resetError);
  setUser(user);
  showAppView();
}

function populateAccountPanel() {
  if (!currentUser) return;
  profileName.value = currentUser.name || "";
  profileEmail.value = currentUser.email || "";
  profilePassword.value = "";
  const hasGoogle = (currentUser.providers || []).includes("google");
  if (hasGoogle) {
    googleLinkStatus.textContent = "Your Google account is connected.";
    connectGoogle.hidden = true;
  } else {
    googleLinkStatus.textContent =
      "Connect the Google account with the same email to sign in with Google.";
    connectGoogle.hidden = false;
  }
}

function openAccountPanel() {
  populateAccountPanel();
  accountPanel.hidden = false;
  verifyMessage.hidden = true;
  clearFormError(profileMessage);
  clearFormError(passwordMessage);
  clearFormError(deleteMessage);
}

function showAuthPanel(mode) {
  const isSignIn = mode === "sign-in";
  const isSignUp = mode === "sign-up";
  const isForgot = mode === "forgot";
  const isReset = mode === "reset";

  const heading = AUTH_HEADINGS[mode] || AUTH_HEADINGS["sign-in"];
  authTitle.textContent = heading[0];
  authSubtitle.textContent = heading[1];

  authTabs.hidden = !(isSignIn || isSignUp);
  authDivider.hidden = !(isSignIn || isSignUp);
  googleBtn.hidden = !(isSignIn || isSignUp);

  signInForm.hidden = !isSignIn;
  signUpForm.hidden = !isSignUp;
  forgotForm.hidden = !isForgot;
  resetForm.hidden = !isReset;

  if (isSignIn || isSignUp) {
    tabSignIn.classList.toggle("is-active", isSignIn);
    tabSignUp.classList.toggle("is-active", isSignUp);
    tabSignIn.setAttribute("aria-selected", String(isSignIn));
    tabSignUp.setAttribute("aria-selected", String(isSignUp));
  }

  clearFormError(signinError);
  clearFormError(signupError);
  clearFormError(forgotError);
  clearFormError(resetError);
  setMessage(forgotSuccess, "", false);
  clearAuthNotice();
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

function consumeAuthParams() {
  const params = new URLSearchParams(window.location.search);
  const info = {
    error: params.get("auth_error"),
    notice: params.get("notice"),
    resetToken: params.get("reset_token"),
  };
  if (info.error || info.notice || info.resetToken) {
    params.delete("auth_error");
    params.delete("notice");
    params.delete("reset_token");
    const query = params.toString();
    const nextUrl = `${window.location.pathname}${query ? `?${query}` : ""}`;
    window.history.replaceState({}, "", nextUrl);
  }
  return info;
}

async function loadSession() {
  const info = consumeAuthParams();

  if (info.resetToken) {
    resetToken = info.resetToken;
    resetForm.reset();
    showAuthView();
    showAuthPanel("reset");
    return;
  }

  let user = null;
  try {
    const response = await fetch("/api/auth/me", { cache: "no-store" });
    if (response.ok) {
      const body = await readJson(response);
      user = body.user || null;
    }
  } catch {
    user = null;
  }

  if (user) {
    enterApp(user);
    if (info.notice) {
      showAppNotice(NOTICE_MESSAGES[info.notice] || "Done.", false);
    } else if (info.error) {
      showAppNotice(
        AUTH_ERROR_MESSAGES[info.error] || "Sign-in failed. Please try again.",
        true,
      );
    }
    if (window.location.pathname !== "/") {
      window.history.replaceState({}, "", "/");
    }
    return;
  }

  const path = window.location.pathname;

  if (user) {
    const hasAuthNotice = Boolean(info.notice || info.error);
    const wantsApp =
      path === "/chat" ||
      path === "/login" ||
      path === "/signup" ||
      (path === "/" && hasAuthNotice);

    if (wantsApp) {
      enterApp(user);
      if (info.notice) {
        showAppNotice(NOTICE_MESSAGES[info.notice] || "Done.", false);
      } else if (info.error) {
        showAppNotice(
          AUTH_ERROR_MESSAGES[info.error] || "Sign-in failed. Please try again.",
          true,
        );
      }
      if (window.location.pathname !== "/chat") {
        window.history.replaceState({}, "", "/chat");
      }
      return;
    }

    setUser(user);
    showLandingView();
    return;
  }

  resetToken = null;
  if (path === "/login" || path === "/signup") {
    showAuthView();
    showAuthPanel(path === "/signup" ? "sign-up" : "sign-in");
    if (info.notice) {
      showAuthNotice(NOTICE_MESSAGES[info.notice] || "Done.", true);
    } else if (info.error) {
      showAuthNotice(
        AUTH_ERROR_MESSAGES[info.error] || "Sign-in failed. Please try again.",
        false,
      );
    }
    return;
  }

  if (path === "/chat") {
    showAuthView();
    showAuthPanel("sign-in");
    if (info.error) {
      showAuthNotice(
        AUTH_ERROR_MESSAGES[info.error] || "Sign-in failed. Please try again.",
        false,
      );
    } else {
      showAuthNotice("Sign in to start chatting with the AI.", true);
    }
    return;
  }

  if (info.error) {
    showAuthView();
    showAuthPanel("sign-in");
    showAuthNotice(
      AUTH_ERROR_MESSAGES[info.error] || "Sign-in failed. Please try again.",
      false,
    );
    return;
  }

  if (info.notice) {
    showAuthView();
    showAuthPanel("sign-in");
    showAuthNotice(NOTICE_MESSAGES[info.notice] || "Done.", true);
    return;
  }

  setUser(null);
  showLandingView();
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

  let checkingStream = false;
  stream.onerror = async () => {
    if (activeJobId !== jobId || checkingStream) return;
    checkingStream = true;
    try {
      const response = await fetch(`/api/jobs/${jobId}`, { cache: "no-store" });
      if (activeJobId !== jobId) return;
      if (response.status === 401) {
        handleSessionExpired();
        return;
      }
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        closeStream();
        activeJobId = null;
        showError(detailMessage(body, "Could not load this explanation."));
        submitBtn.disabled = Boolean(currentUser && !currentUser.email_verified);
        return;
      }
      const job = await response.json();
      handleEvent(job);
    } catch {
      // Network error: EventSource will retry on its own.
    } finally {
      checkingStream = false;
    }
  };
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

function handleSessionExpired() {
  setUser(null);
  resetAppState();
  showAuthView();
  showAuthPanel("sign-in");
  window.history.replaceState({}, "", "/login");
  showAuthNotice("Your session expired. Please sign in again.");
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

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = questionInput.value.trim();
  if (question.length < 3) return;

  closeStream();
  activeJobId = null;
  submitBtn.disabled = true;
  questionEcho.hidden = false;
  questionEcho.textContent = question;
  chatWelcome.hidden = true;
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
      handleSessionExpired();
      return;
    }

    if (response.status === 403) {
      const body = await response.json().catch(() => ({}));
      throw new Error(
        detailMessage(body, "Please verify your email address to use the AI agent."),
      );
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
    submitBtn.disabled = Boolean(currentUser && !currentUser.email_verified);
  }
});

document.querySelectorAll(".suggestion").forEach((button) => {
  button.addEventListener("click", () => {
    questionInput.value = button.dataset.question || button.textContent.trim();
    form.requestSubmit();
  });
});

document.querySelectorAll(".pw-toggle").forEach((button) => {
  button.addEventListener("click", () => {
    const input = document.getElementById(button.dataset.target);
    if (!input) return;
    const showing = input.type === "text";
    input.type = showing ? "password" : "text";
    button.textContent = showing ? "Show" : "Hide";
    button.setAttribute("aria-label", showing ? "Show password" : "Hide password");
  });
});

tabSignIn.addEventListener("click", () => {
  window.history.replaceState({}, "", "/login");
  showAuthPanel("sign-in");
});
tabSignUp.addEventListener("click", () => {
  window.history.replaceState({}, "", "/signup");
  showAuthPanel("sign-up");
});
forgotLink.addEventListener("click", () => showAuthPanel("forgot"));
forgotBack.addEventListener("click", () => showAuthPanel("sign-in"));
resetBack.addEventListener("click", () => {
  resetToken = null;
  showAuthPanel("sign-in");
});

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
      body: JSON.stringify({
        email,
        password,
        remember: signinRemember.checked,
      }),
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
    window.history.replaceState({}, "", "/chat");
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
      body: JSON.stringify({
        name,
        email,
        password,
        remember: signupRemember.checked,
      }),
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
    window.history.replaceState({}, "", "/chat");
    enterApp(body.user);
    if (body.verification_email === "sent") {
      showAppNotice(
        "Account created. Verification email sent — check your inbox to unlock the AI agent.",
        false,
      );
    } else if (body.verification_email === "dev_logged") {
      showAppNotice(
        "Account created. Email delivery isn't configured; in local development, open the verification link from the server log.",
        true,
      );
    } else {
      showAppNotice(
        "Account created, but the verification email could not be sent. Use Resend verification email to try again.",
        true,
      );
    }
  } catch {
    showFormError(signupError, "Could not reach the server. Please try again.");
  } finally {
    signupSubmit.disabled = false;
    signupSubmit.textContent = "Create account";
  }
});

forgotForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFormError(forgotError);
  setMessage(forgotSuccess, "", false);
  const email = forgotEmail.value.trim();
  if (!email) {
    showFormError(forgotError, "Enter your email address.");
    return;
  }

  forgotSubmit.disabled = true;
  forgotSubmit.textContent = "Sending…";
  try {
    const response = await fetch("/api/auth/forgot-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    });
    const body = await readJson(response);
    if (!response.ok) {
      showFormError(
        forgotError,
        detailMessage(body, "Could not send the reset link. Please try again."),
      );
      return;
    }
    setMessage(
      forgotSuccess,
      body.email_configured === false
        ? "If an account with that email exists, the reset link was written to the server log (local dev)."
        : "If an account with that email exists, a reset link has been sent.",
      false,
    );
  } catch {
    showFormError(forgotError, "Could not reach the server. Please try again.");
  } finally {
    forgotSubmit.disabled = false;
    forgotSubmit.textContent = "Send reset link";
  }
});

resetForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFormError(resetError);
  const password = resetPassword.value;
  const confirm = resetConfirm.value;
  if (!resetToken) {
    showFormError(resetError, "This reset link is invalid or has expired.");
    return;
  }
  if (password.length < 8) {
    showFormError(resetError, "Password must be at least 8 characters.");
    return;
  }
  if (password !== confirm) {
    showFormError(resetError, "Passwords do not match.");
    return;
  }

  resetSubmit.disabled = true;
  resetSubmit.textContent = "Updating…";
  try {
    const response = await fetch("/api/auth/reset-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token: resetToken, password }),
    });
    const body = await readJson(response);
    if (!response.ok) {
      showFormError(
        resetError,
        detailMessage(body, "Could not reset your password. Please try again."),
      );
      return;
    }
    resetToken = null;
    resetForm.reset();
    window.history.replaceState({}, "", "/login");
    showAuthPanel("sign-in");
    showAuthNotice(
      "Password updated. Sign in with your new password.",
      true,
    );
  } catch {
    showFormError(resetError, "Could not reach the server. Please try again.");
  } finally {
    resetSubmit.disabled = false;
    resetSubmit.textContent = "Update password";
  }
});

accountBtn.addEventListener("click", () => {
  if (accountPanel.hidden) openAccountPanel();
  else accountPanel.hidden = true;
});
accountClose.addEventListener("click", () => {
  accountPanel.hidden = true;
});

profileForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFormError(profileMessage);
  const name = profileName.value.trim();
  const email = profileEmail.value.trim();
  if (!name || !email) {
    showFormError(profileMessage, "Enter your name and email address.");
    return;
  }
  const previousEmail = currentUser ? currentUser.email : "";
  profileSubmit.disabled = true;
  profileSubmit.textContent = "Saving…";
  try {
    const response = await fetch("/api/auth/me", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, email, current_password: profilePassword.value }),
    });
    const body = await readJson(response);
    if (!response.ok) {
      showFormError(
        profileMessage,
        detailMessage(body, "Could not update your profile."),
      );
      return;
    }
    setUser(body.user);
    populateAccountPanel();
    const emailChanged = email.toLowerCase() !== previousEmail;
    if (!emailChanged) {
      setMessage(profileMessage, "Profile saved.", false);
    } else if (body.verification_email === "sent") {
      setMessage(
        profileMessage,
        "Profile saved. Check your inbox to verify the new email address.",
        false,
      );
    } else if (body.verification_email === "dev_logged") {
      setMessage(
        profileMessage,
        "Profile saved. Email delivery isn't configured; in local development, open the verification link from the server log.",
        false,
      );
    } else {
      setMessage(
        profileMessage,
        "Profile saved, but the verification email could not be sent. Use Resend verification email to try again.",
        true,
      );
    }
  } catch {
    showFormError(profileMessage, "Could not reach the server. Please try again.");
  } finally {
    profileSubmit.disabled = false;
    profileSubmit.textContent = "Save profile";
  }
});

passwordForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFormError(passwordMessage);
  const newValue = newPassword.value;
  if (newValue.length < 8) {
    showFormError(passwordMessage, "Password must be at least 8 characters.");
    return;
  }
  passwordSubmit.disabled = true;
  passwordSubmit.textContent = "Updating…";
  try {
    const response = await fetch("/api/auth/change-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        current_password: currentPassword.value,
        new_password: newValue,
      }),
    });
    const body = await readJson(response);
    if (!response.ok) {
      showFormError(
        passwordMessage,
        detailMessage(body, "Could not update your password."),
      );
      return;
    }
    passwordForm.reset();
    setMessage(
      passwordMessage,
      "Password updated. Other sessions were signed out.",
      false,
    );
  } catch {
    showFormError(passwordMessage, "Could not reach the server. Please try again.");
  } finally {
    passwordSubmit.disabled = false;
    passwordSubmit.textContent = "Update password";
  }
});

resendVerifyBtn.addEventListener("click", async () => {
  verifyMessage.hidden = true;
  resendVerifyBtn.disabled = true;
  try {
    const response = await fetch("/api/auth/resend-verification", {
      method: "POST",
    });
    const body = await readJson(response);
    if (!response.ok) {
      verifyMessage.hidden = false;
      verifyMessage.className = "inline-message is-error";
      verifyMessage.textContent = detailMessage(
        body,
        "Could not send the verification email.",
      );
      return;
    }
    verifyMessage.hidden = false;
    verifyMessage.className =
      body.email === "sent" ? "inline-message" : "inline-message is-error";
    if (body.email === "sent") {
      verifyMessage.textContent = "Verification email sent. Check your inbox.";
    } else if (body.email === "dev_logged") {
      verifyMessage.className = "inline-message";
      verifyMessage.textContent =
        "Email delivery isn't configured. In local development, open the verification link from the server log.";
    } else if (body.email === "already_verified") {
      verifyMessage.className = "inline-message";
      verifyMessage.textContent = "Your email is already verified.";
    } else {
      verifyMessage.textContent = "Could not send the verification email.";
    }
  } catch {
    verifyMessage.hidden = false;
    verifyMessage.className = "inline-message is-error";
    verifyMessage.textContent = "Could not reach the server.";
  } finally {
    resendVerifyBtn.disabled = false;
  }
});

signOutAllBtn.addEventListener("click", async () => {
  signOutAllBtn.disabled = true;
  try {
    await fetch("/api/auth/sign-out-all", { method: "POST" });
  } catch {
    // Clear the local view even if the request fails.
  }
  signOutAllBtn.disabled = false;
  window.history.replaceState({}, "", "/");
  setUser(null);
  resetAppState();
  showLandingView();
});

deleteForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFormError(deleteMessage);
  if (!deleteConfirm.checked) {
    showFormError(deleteMessage, "Confirm account deletion first.");
    return;
  }
  deleteAccountBtn.disabled = true;
  deleteAccountBtn.textContent = "Deleting…";
  try {
    const response = await fetch("/api/auth/delete-account", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        password: deletePassword.value || null,
        confirm: deleteConfirm.checked,
        confirm_email: deleteEmail.value.trim(),
      }),
    });
    const body = await readJson(response);
    if (!response.ok) {
      showFormError(
        deleteMessage,
        detailMessage(body, "Could not delete your account."),
      );
      return;
    }
    deleteForm.reset();
    window.history.replaceState({}, "", "/");
    setUser(null);
    resetAppState();
    showLandingView();
  } catch {
    showFormError(deleteMessage, "Could not reach the server. Please try again.");
  } finally {
    deleteAccountBtn.disabled = false;
    deleteAccountBtn.textContent = "Delete account";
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
  window.history.replaceState({}, "", "/");
  setUser(null);
  resetAppState();
  showLandingView();
});

window.addEventListener("pageshow", (event) => {
  if (event.persisted) loadSession();
});
window.addEventListener("popstate", () => {
  loadSession();
});

loadSession();
