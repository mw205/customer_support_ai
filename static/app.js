const chatForm = document.getElementById("chatForm");
const messageInput = document.getElementById("messageInput");
const userIdInput = document.getElementById("userId");
const chatMessages = document.getElementById("chatMessages");
const sendButton = document.getElementById("sendButton");
const statusPill = document.getElementById("statusPill");
const escalationBanner = document.getElementById("escalationBanner");
const routeBadge = document.getElementById("routeBadge");
const confidenceBadge = document.getElementById("confidenceBadge");
const traceBadge = document.getElementById("traceBadge");
const helperText = document.getElementById("helperText");
const suggestions = document.getElementById("suggestions");

function autoResize() {
  messageInput.style.height = "auto";
  messageInput.style.height = `${Math.min(messageInput.scrollHeight, 144)}px`;
}

function scrollToBottom() {
  chatMessages.scrollTo({
    top: chatMessages.scrollHeight,
    behavior: "smooth",
  });
}

function createBubble(role, content, options = {}) {
  const bubble = document.createElement("article");
  const baseClass =
    "max-w-[88%] rounded-[24px] px-4 py-3 text-sm leading-7 shadow-lg animate-floatIn";

  if (role === "user") {
    bubble.className =
      `${baseClass} self-end rounded-br-md bg-coral text-white`;
  } else if (role === "system") {
    bubble.className =
      `${baseClass} self-center border border-amber-300/20 bg-amber-400/10 text-amber-100`;
  } else {
    bubble.className =
      `${baseClass} self-start rounded-bl-md border border-white/10 bg-white/8 text-slate-100`;
  }

  if (options.html) {
    bubble.innerHTML = content;
  } else {
    bubble.textContent = content;
  }

  chatMessages.appendChild(bubble);
  scrollToBottom();
  return bubble;
}

function createTypingIndicator() {
  const wrapper = document.createElement("article");
  wrapper.className =
    "max-w-[120px] self-start rounded-[24px] rounded-bl-md border border-white/10 bg-white/8 px-4 py-3 shadow-lg animate-floatIn";
  wrapper.innerHTML = `
    <div class="flex items-center gap-1.5">
      <span class="h-2.5 w-2.5 rounded-full bg-slate-300 animate-pulseDots"></span>
      <span class="h-2.5 w-2.5 rounded-full bg-slate-300 animate-pulseDots [animation-delay:140ms]"></span>
      <span class="h-2.5 w-2.5 rounded-full bg-slate-300 animate-pulseDots [animation-delay:280ms]"></span>
    </div>
  `;
  chatMessages.appendChild(wrapper);
  scrollToBottom();
  return wrapper;
}

function setBusyState(isBusy) {
  sendButton.disabled = isBusy;
  messageInput.disabled = isBusy;
  userIdInput.disabled = isBusy;
  statusPill.textContent = isBusy ? "Thinking" : "Ready";
  statusPill.className = isBusy
    ? "rounded-full border border-coral/30 bg-coral/10 px-3 py-1 text-xs font-semibold text-coral-100"
    : "rounded-full border border-teal-400/30 bg-teal-400/10 px-3 py-1 text-xs font-semibold text-teal-200";
}

function applyMetadata(metadata = {}) {
  const route = metadata.route || "unknown";
  const confidence =
    typeof metadata.confidence === "number" ? metadata.confidence.toFixed(2) : "-";
  routeBadge.textContent = route;
  confidenceBadge.textContent = confidence;
  traceBadge.textContent = metadata.trace_id || "-";

  const guardrailReasons = Array.isArray(metadata.guardrail_reasons)
    ? metadata.guardrail_reasons
    : [];
  helperText.textContent = guardrailReasons.length
    ? `Guardrails triggered: ${guardrailReasons.join(", ")}`
    : "Response validated without escalation triggers.";
}

async function sendMessage(message) {
  const userId = userIdInput.value.trim();
  if (!userId) {
    createBubble("system", "Please enter a user ID before starting the chat.");
    userIdInput.focus();
    return;
  }

  createBubble("user", message);
  escalationBanner.classList.add("hidden");
  setBusyState(true);

  const typingIndicator = createTypingIndicator();

  try {
    const response = await fetch("/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        user_id: userId,
        message,
      }),
    });

    const data = await response.json();
    typingIndicator.remove();

    if (!response.ok) {
      const errorMessage = data.detail || "The server could not process the request.";
      createBubble("system", errorMessage);
      helperText.textContent = "Request failed.";
      return;
    }

    createBubble("assistant", data.response);
    applyMetadata(data.metadata);

    if (data.escalated) {
      escalationBanner.classList.remove("hidden");
      createBubble("system", "Escalated to human support.");
    }
  } catch (error) {
    typingIndicator.remove();
    createBubble("system", "Connection error. Check that the FastAPI server is running.");
    helperText.textContent = "Network error.";
  } finally {
    setBusyState(false);
    messageInput.value = "";
    autoResize();
    messageInput.focus();
  }
}

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = messageInput.value.trim();
  if (!message) {
    return;
  }
  await sendMessage(message);
});

messageInput.addEventListener("input", autoResize);
messageInput.addEventListener("keydown", async (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    const message = messageInput.value.trim();
    if (!message || sendButton.disabled) {
      return;
    }
    await sendMessage(message);
  }
});

suggestions.addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-message]");
  if (!button || sendButton.disabled) {
    return;
  }
  messageInput.value = button.dataset.message || "";
  autoResize();
  await sendMessage(messageInput.value.trim());
});

autoResize();
