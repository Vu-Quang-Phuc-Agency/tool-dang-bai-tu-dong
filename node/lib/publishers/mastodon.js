"use strict";

/** Mastodon: đăng trạng thái chữ + tối đa 4 ảnh hoặc 1 video. */

const fs = require("node:fs");
const path = require("node:path");
const core = require("../core");
const { sleep } = require("../util");
const {
  envFirst, request, jsonParse, providerError,
  fullText, chunkText, postImagePaths, postVideoPath,
} = require("./common");

function instance() {
  let url = envFirst("MASTODON_INSTANCE", "mastodon_instance.txt").trim();
  if (!url) return "";
  if (!/^https?:\/\//i.test(url)) url = "https://" + url;
  return url.replace(/\/+$/, "");
}

function token() {
  return envFirst("MASTODON_TOKEN", "mastodon_token.txt");
}

function maxChars() {
  const raw = envFirst("MASTODON_MAX_CHARS", "mastodon_max_chars.txt");
  const n = parseInt(raw, 10);
  return Number.isInteger(n) && n > 0 ? n : 500;
}

function visibility() {
  return (envFirst("MASTODON_VISIBILITY", "mastodon_visibility.txt") || "public").trim();
}

function headers(access, json = false) {
  return {
    Authorization: "Bearer " + access,
    ...(json ? { "Content-Type": "application/json" } : {}),
  };
}

async function mastodonApi(method, apiPath, body, isForm = false, access = token()) {
  const base = instance();
  if (!base) throw new core.PostError("Chưa có mastodon_instance.txt.");
  if (!access) throw new core.PostError("Chưa có mastodon_token.txt.");
  const res = await request(
    method,
    base + apiPath,
    body === null || body === undefined ? null : (isForm ? body : JSON.stringify(body)),
    headers(access, body !== null && body !== undefined && !isForm),
    300000
  );
  const text = res.body.toString("utf8");
  let json = {};
  if (text.trim()) {
    try { json = JSON.parse(text); } catch { json = {}; }
  }
  if (res.status >= 400) {
    throw new core.PostError(`Mastodon báo lỗi (${res.status}): ${providerError(json, res)}`);
  }
  return { json, status: res.status };
}

async function waitMedia(id, access) {
  for (let i = 0; i < 30; i++) {
    const { json, status } = await mastodonApi("GET", `/api/v1/media/${id}`, null, false, access);
    if (status === 200 && json.url) return json;
    if (json.error) throw new core.PostError(`Mastodon xử lý media lỗi: ${json.error}`);
    await sleep(3000);
  }
  throw new core.PostError("Mastodon xử lý media quá lâu, thử lại sau.");
}

async function uploadMedia(access, filePath, isVideo) {
  const data = isVideo ? fs.readFileSync(filePath) : await core.prepareImage(filePath);
  const type = isVideo ? ({ ".mov": "video/quicktime", ".webm": "video/webm" }[path.extname(filePath).toLowerCase()] || "video/mp4") : "image/jpeg";
  const form = new FormData();
  form.append("file", new Blob([data], { type }), path.basename(filePath));
  const res = await request(
    "POST",
    instance() + "/api/v2/media",
    form,
    { Authorization: "Bearer " + access },
    300000
  );
  const json = jsonParse(res.body, "Mastodon");
  if (res.status >= 400) {
    throw new core.PostError(`Mastodon từ chối media (${res.status}): ${providerError(json, res)}`);
  }
  if (!json.id) throw new core.PostError("Mastodon không trả về media id.");
  if (json.url) return json.id;
  await waitMedia(json.id, access);
  return json.id;
}

async function publishMastodon(post) {
  const access = token();
  if (!instance() || !access) {
    throw new core.PostError("Chưa cấu hình Mastodon: cần mastodon_instance.txt và mastodon_token.txt.");
  }
  const chunks = chunkText(fullText(post), maxChars(), 10);
  const mediaIds = [];
  const video = postVideoPath(post);
  if (video) {
    mediaIds.push(await uploadMedia(access, video, true));
  } else {
    for (const file of postImagePaths(post).slice(0, 4)) {
      try {
        mediaIds.push(await uploadMedia(access, file, false));
      } catch (e) {
        console.warn(`Cảnh báo Mastodon: bỏ ảnh ${path.basename(file)} vì ${e.message}`);
      }
    }
  }

  let first = null;
  let prevId = "";
  for (let i = 0; i < chunks.length; i++) {
    const body = { status: chunks[i], visibility: visibility() };
    if (prevId) body.in_reply_to_id = prevId;
    if (i === 0 && mediaIds.length) body.media_ids = mediaIds;
    const { json } = await mastodonApi("POST", "/api/v1/statuses", body, false, access);
    if (!json.id) throw new core.PostError(`Mastodon không trả về status id: ${JSON.stringify(json).slice(0, 300)}`);
    if (!first) first = json;
    prevId = json.id;
  }
  return { id: first.id, permalink: first.url || "" };
}

async function verify() {
  const { json } = await mastodonApi("GET", "/api/v1/accounts/verify_credentials", null, false, token());
  return json;
}

async function instanceInfo() {
  const base = instance();
  if (!base) throw new core.PostError("Chưa có mastodon_instance.txt.");
  const res = await request("GET", base + "/api/v2/instance", null, {});
  const json = jsonParse(res.body, "Mastodon");
  if (res.status >= 400) throw new core.PostError(`Mastodon báo lỗi (${res.status}): ${providerError(json, res)}`);
  return json;
}

module.exports = {
  publishMastodon, instance, token, maxChars, visibility, verify, instanceInfo, mastodonApi,
};
