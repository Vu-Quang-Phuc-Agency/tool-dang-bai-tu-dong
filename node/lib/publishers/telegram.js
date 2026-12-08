"use strict";

/** Telegram: gửi bài vào chat/kênh qua Bot API. */

const core = require("../core");
const {
  envFirst, request, jsonParse, providerError, fullText, chunkText, publicImageUrls, publicVideoUrl,
} = require("./common");

const API = (process.env.TELEGRAM_API_BASE || "https://api.telegram.org").replace(/\/+$/, "");
const TEXT_LIMIT = 4000; // Telegram giới hạn 4096, chừa chỗ an toàn

function botToken() {
  return envFirst("TELEGRAM_BOT_TOKEN", "telegram_bot_token.txt");
}

function chatId() {
  return envFirst("TELEGRAM_CHAT_ID", "telegram_chat_id.txt");
}

async function tgApi(method, payload, token = botToken()) {
  if (!token) throw new core.PostError("Chưa có telegram_bot_token.txt.");
  const res = await request(
    "POST",
    `${API}/bot${token}/${method}`,
    JSON.stringify(payload || {}),
    { "Content-Type": "application/json" },
    60000
  );
  const json = jsonParse(res.body, "Telegram");
  if (res.status >= 400 || !json.ok) {
    throw new core.PostError(`Telegram báo lỗi: ${providerError(json, res)}`);
  }
  return json.result;
}

async function verify(token = botToken(), chat = chatId()) {
  const me = await tgApi("getMe", {}, token);
  let info = null;
  if (chat) {
    try {
      info = await tgApi("getChat", { chat_id: chat }, token);
    } catch (e) {
      throw new core.PostError(`Không tìm thấy chat ${chat}. Bot phải được thêm vào nhóm/kênh và có quyền đăng. (${e.message})`);
    }
  }
  return { me, chat: info };
}

async function publishTelegram(post) {
  const token = botToken();
  const chat = chatId();
  if (!token || !chat) {
    throw new core.PostError("Chưa cấu hình Telegram: cần telegram_bot_token.txt và telegram_chat_id.txt.");
  }
  const chunks = chunkText(fullText(post), TEXT_LIMIT, 10);
  let firstId = "";
  for (const text of chunks) {
    const msg = await tgApi("sendMessage", {
      chat_id: chat,
      text,
      disable_web_page_preview: true,
    }, token);
    if (!firstId) firstId = String(msg.message_id || "");
  }

  const urls = await publicImageUrls(post, 10);
  if (urls.length === 1) {
    await tgApi("sendPhoto", { chat_id: chat, photo: urls[0] }, token);
  } else if (urls.length > 1) {
    await tgApi("sendMediaGroup", {
      chat_id: chat,
      media: urls.map((url) => ({ type: "photo", media: url })),
    }, token);
  }

  const video = await publicVideoUrl(post);
  if (video) {
    await tgApi("sendVideo", { chat_id: chat, video, supports_streaming: true }, token);
  }

  const permalink = chat.startsWith("@") && firstId ? `https://t.me/${chat.slice(1)}/${firstId}` : "";
  return { id: firstId, permalink };
}

module.exports = { publishTelegram, botToken, chatId, tgApi, verify };
