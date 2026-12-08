"use strict";

/** Discord: gửi bài qua webhook (không cần bot). */

const core = require("../core");
const {
  envFirst, request, jsonParse, providerError, fullText, chunkText, publicImageUrls,
} = require("./common");

const TEXT_LIMIT = 2000;

function webhookUrl() {
  return envFirst("DISCORD_WEBHOOK_URL", "discord_webhook_url.txt");
}

function withWait(url) {
  const u = new URL(url);
  u.searchParams.set("wait", "true");
  return u.toString();
}

async function discordSend(payload, url = webhookUrl(), method = "POST") {
  if (!url) throw new core.PostError("Chưa có discord_webhook_url.txt.");
  const endpoint = method === "POST" ? withWait(url) : url;
  for (let attempt = 0; attempt < 3; attempt++) {
    const res = await request(
      method,
      endpoint,
      method === "POST" ? JSON.stringify(payload || {}) : null,
      method === "POST" ? { "Content-Type": "application/json" } : {},
      60000
    );
    const text = res.body.toString("utf8");
    let json = {};
    if (text.trim()) {
      try { json = JSON.parse(text); } catch { json = {}; }
    }
    if (res.status === 429) {
      const wait = Number(json.retry_after || 2);
      await new Promise((r) => setTimeout(r, Math.min(wait, 30) * 1000));
      continue;
    }
    if (res.status >= 400) {
      throw new core.PostError(`Discord báo lỗi (${res.status}): ${providerError(json, res)}`);
    }
    return json;
  }
  throw new core.PostError("Discord báo giới hạn gửi (HTTP 429), thử lại sau.");
}

async function webhookInfo() {
  return discordSend(null, webhookUrl(), "GET");
}

async function publishDiscord(post) {
  const chunks = chunkText(fullText(post), TEXT_LIMIT, 10);
  const urls = await publicImageUrls(post, 10);
  const embeds = urls.map((url) => ({ image: { url } }));
  let first = null;
  for (let i = 0; i < chunks.length; i++) {
    const payload = { content: chunks[i], allowed_mentions: { parse: [] } };
    if (i === 0 && embeds.length) payload.embeds = embeds;
    const result = await discordSend(payload);
    if (!first) first = result || {};
  }
  let permalink = "";
  if (first && first.id) {
    try {
      const info = await webhookInfo();
      if (info.guild_id && info.channel_id) {
        permalink = `https://discord.com/channels/${info.guild_id}/${info.channel_id}/${first.id}`;
      }
    } catch {
      // link chỉ để hiển thị
    }
  }
  return { id: first && first.id ? String(first.id) : "", permalink };
}

module.exports = { publishDiscord, webhookUrl, discordSend, webhookInfo };
