const $ = (id) => document.getElementById(id);

const apiBaseInput = $("apiBase");
const sessionIdInput = $("sessionId");
const userIdInput = $("userId");
const tenantIdInput = $("tenantId");
const createSessionBtn = $("createSessionBtn");
const sessionStatus = $("sessionStatus");
const chatStatus = $("chatStatus");
const messagesEl = $("messages");
const chatForm = $("chatForm");
const contentInput = $("content");

function appendMessage(role, text) {
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = `${role === "user" ? "你" : "助手"}: ${text}`;
  messagesEl.appendChild(div);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return div;
}

async function createOrReuseSession() {
  const payload = {
    session_id: sessionIdInput.value.trim(),
    user_id: userIdInput.value.trim(),
    tenant_id: tenantIdInput.value.trim() || "t001",
    status: "active",
  };

  sessionStatus.textContent = "正在创建会话...";
  try {
    const resp = await fetch(`${apiBaseInput.value.trim()}/v1/sessions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (resp.ok) {
      sessionStatus.textContent = `会话可用: ${data.session_id}`;
      return;
    }
    if (resp.status === 409) {
      sessionStatus.textContent = "会话已存在，已复用。";
      return;
    }
    sessionStatus.textContent = `创建失败: ${data.detail || resp.status}`;
  } catch (err) {
    sessionStatus.textContent = `网络错误: ${err.message}`;
  }
}

async function sendMessage(content) {
  const payload = {
    session_id: sessionIdInput.value.trim(),
    user_id: userIdInput.value.trim(),
    content,
  };

  const resp = await fetch(`${apiBaseInput.value.trim()}/v1/chat/messages`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await resp.json();
  if (!resp.ok) {
    throw new Error(data.detail || `HTTP ${resp.status}`);
  }
  return data;
}

async function streamAnswer(envelope, assistantDiv) {
  const url = new URL(`${apiBaseInput.value.trim()}/v1/chat/stream`);
  url.searchParams.set("session_id", envelope.session_id);
  url.searchParams.set("user_id", userIdInput.value.trim());
  url.searchParams.set("message_id", envelope.message_id);
  url.searchParams.set("response_message_id", envelope.response_message_id);

  const resp = await fetch(url, {
    method: "GET",
    headers: { Accept: "text/event-stream" },
  });
  if (!resp.ok || !resp.body) {
    throw new Error(`流连接失败: HTTP ${resp.status}`);
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop() || "";

    for (const chunk of chunks) {
      if (!chunk.includes("event:")) continue;
      const eventLine = chunk.split("\n").find((line) => line.startsWith("event:"));
      const dataLine = chunk.split("\n").find((line) => line.startsWith("data:"));
      if (!eventLine || !dataLine) continue;

      const eventName = eventLine.replace("event:", "").trim();
      const payload = JSON.parse(dataLine.replace("data:", "").trim());

      if (eventName === "token") {
        assistantDiv.textContent += payload.delta;
      } else if (eventName === "error") {
        chatStatus.textContent = `流错误: ${payload.message || "unknown"}`;
      } else if (eventName === "done") {
        chatStatus.textContent = "响应完成";
      }
    }
  }
}

createSessionBtn.addEventListener("click", createOrReuseSession);

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const content = contentInput.value.trim();
  if (!content) return;

  appendMessage("user", content);
  contentInput.value = "";
  chatStatus.textContent = "正在请求...";

  const assistantDiv = appendMessage("assistant", "");
  try {
    const envelope = await sendMessage(content);
    await streamAnswer(envelope, assistantDiv);
  } catch (err) {
    assistantDiv.textContent = "请求失败";
    chatStatus.textContent = err.message;
  }
});
