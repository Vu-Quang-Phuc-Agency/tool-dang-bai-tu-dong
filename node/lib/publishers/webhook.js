"use strict";

/** Webhook tổng quát: gửi JSON sang n8n / Make / Zapier hoặc dịch vụ tự viết. */

const crypto = require("node:crypto");
const core = require("../core");
const {
  envFirst, request, providerError, fullText, postParts, postImageNames,
  publicImageUrls, publicVideoUrl,
} = require("./common");

function webhookUrl() {
  return envFirst("WEBHOOK_URL", "webhook_url.txt");
}

function secret() {
  return envFirst("WEBHOOK_SECRET", "webhook_secret.txt");
}

function sign(body, key) {
  return "sha256=" + crypto.createHmac("sha256", key).update(body).digest("hex");
}

function pickLink(json) {
  if (!json) return "";
  for (const k of ["permalink", "url", "link", "html_url", "post_url"]) {
    if (json[k]) return String(json[k]);
  }
  return "";
}

function pickId(json) {
  if (!json) return "";
  for (const k of ["id", "post_id", "message_id", "name", "key"]) {
    if (json[k] !== undefined && json[k] !== null && json[k] !== "") return String(json[k]);
  }
  return "";
}

async function publishWebhook(post) {
  const url = webhookUrl();
  if (!url) throw new core.PostError("Chưa có webhook_url.txt.");
  if (!/^https?:\/\//i.test(url)) throw new core.PostError("webhook_url.txt phải là URL http(s).");

  const images = await publicImageUrls(post, 10);
  let video = "";
  try {
    video = await publicVideoUrl(post);
  } catch (e) {
    console.warn(`Cảnh báo webhook: không lấy được link video: ${e.message}`);
  }
  const payload = {
    event: "post.publish",
    platform: "webhook",
    post_id: post.id,
    text: fullText(post),
    parts: postParts(post),
    angle: post.angle || "",
    spoiler: !!post.spoiler,
    image_names: postImageNames(post),
    images,
    video_name: post.video || "",
    video,
    created_at: new Date().toISOString(),
  };
  const body = JSON.stringify(payload);
  const headers = { "Content-Type": "application/json", "X-Threads-Studio-Event": "post.publish" };
  const key = secret();
  if (key) headers["X-Threads-Studio-Signature"] = sign(body, key);

  const res = await request("POST", url, body, headers, 60000);
  const text = res.body.toString("utf8");
  let json = null;
  if (text.trim()) {
    try { json = JSON.parse(text); } catch { json = null; }
  }
  if (res.status >= 400) {
    throw new core.PostError(`Webhook báo lỗi (${res.status}): ${providerError(json, res)}`);
  }
  return { id: pickId(json), permalink: pickLink(json) };
}

module.exports = { publishWebhook, webhookUrl, secret, sign };
