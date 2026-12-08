"use strict";

/** X (Twitter): đăng chữ + tối đa 4 ảnh, tự chia chuỗi khi vượt giới hạn ký tự. */

const core = require("../core");
const {
  envFirst, jsonFile, writeJson, request, jsonParse, providerError, hasCredential,
  postImagePaths, fullText, chunkText,
} = require("./common");

const API = (process.env.X_API_BASE || "https://api.x.com").replace(/\/+$/, "");
const TOKEN_URL = API + "/2/oauth2/token";
const MAX_IMAGES = 4;
const MAX_MEDIA_BYTES = 5 * 1024 * 1024;

function client() {
  return {
    id: envFirst("X_CLIENT_ID", "x_client_id.txt"),
    secret: envFirst("X_CLIENT_SECRET", "x_client_secret.txt"),
  };
}

function maxChars() {
  const raw = envFirst("X_MAX_CHARS", "x_max_chars.txt");
  const n = parseInt(raw, 10);
  return Number.isInteger(n) && n > 0 ? n : 280;
}

function tokenData() {
  const data = jsonFile("x_token.json") || {};
  if (!hasCredential("x_token.json") && process.env.X_ACCESS_TOKEN) data.access_token = process.env.X_ACCESS_TOKEN;
  if (!hasCredential("x_token.json") && process.env.X_REFRESH_TOKEN) data.refresh_token = process.env.X_REFRESH_TOKEN;
  const { id, secret } = client();
  if (id && !data.client_id) data.client_id = id;
  if (secret && !data.client_secret) data.client_secret = secret;
  return data;
}

function tokenAuthHeaders(clientId, secret) {
  if (!secret) return {};
  return { Authorization: "Basic " + Buffer.from(`${clientId}:${secret}`).toString("base64") };
}

async function refreshToken(data) {
  const clientId = data.client_id || client().id;
  const secret = data.client_secret || client().secret;
  if (!clientId || !data.refresh_token) return "";
  const body = new URLSearchParams({
    grant_type: "refresh_token",
    refresh_token: data.refresh_token,
    client_id: clientId,
  });
  const res = await request("POST", TOKEN_URL, body, {
    "Content-Type": "application/x-www-form-urlencoded",
    ...tokenAuthHeaders(clientId, secret),
  });
  const json = jsonParse(res.body, "X");
  if (res.status >= 400 || !json.access_token) {
    throw new core.PostError(`Không làm mới được token X: ${providerError(json, res)}`);
  }
  data.access_token = json.access_token;
  if (json.refresh_token) data.refresh_token = json.refresh_token;
  data.expires_at = Date.now() / 1000 + Number(json.expires_in || 7200);
  data.scope = json.scope || data.scope || "";
  data.token_type = json.token_type || data.token_type || "bearer";
  writeJson("x_token.json", data);
  return data.access_token;
}

async function accessToken() {
  const data = tokenData();
  const expires = Number(data.expires_at || 0);
  if (data.access_token && (!expires || expires > Date.now() / 1000 + 60)) return data.access_token;
  const refreshed = await refreshToken(data);
  if (refreshed) return refreshed;
  if (data.access_token) return data.access_token; // token không ghi hạn, cứ thử dùng
  throw new core.PostError("Chưa có token X. Chạy: node cli.js --auth x");
}

async function xApi(method, apiPath, body, access, timeout = 60000) {
  const res = await request(
    method,
    API + apiPath,
    body === null || body === undefined ? null : JSON.stringify(body),
    {
      Authorization: "Bearer " + access,
      ...(body === null || body === undefined ? {} : { "Content-Type": "application/json" }),
    },
    timeout
  );
  const json = jsonParse(res.body, "X");
  if (res.status >= 400 || json.errors) {
    if (res.status === 429) {
      throw new core.PostError("X báo chạm giới hạn đăng bài (HTTP 429), thử lại sau.");
    }
    throw new core.PostError(`X báo lỗi (${res.status}): ${providerError(json, res)}`);
  }
  return json;
}

async function me(access) {
  const json = await xApi("GET", "/2/users/me", null, access);
  return json.data || {};
}

async function uploadImage(buffer, access) {
  if (buffer.length > MAX_MEDIA_BYTES) {
    throw new core.PostError(`Ảnh ${(buffer.length / 1024 / 1024).toFixed(1)} MB, X chỉ nhận tối đa 5 MB.`);
  }
  const form = new FormData();
  form.append("media", new Blob([buffer], { type: "image/jpeg" }), "image.jpg");
  form.append("media_category", "tweet_image");
  form.append("media_type", "image/jpeg");
  const res = await request("POST", API + "/2/media/upload", form, { Authorization: "Bearer " + access }, 120000);
  const json = jsonParse(res.body, "X");
  if (res.status >= 400 || json.errors) {
    throw new core.PostError(`X từ chối tải ảnh (${res.status}): ${providerError(json, res)}`);
  }
  const id = (json.data || {}).id || "";
  if (!id) throw new core.PostError("X không trả về media id.");
  return String(id);
}

async function publishX(post) {
  const access = await accessToken();
  const chunks = chunkText(fullText(post), maxChars(), 10);
  const mediaIds = [];
  for (const file of postImagePaths(post).slice(0, MAX_IMAGES)) {
    try {
      mediaIds.push(await uploadImage(await core.prepareImage(file), access));
    } catch (e) {
      console.warn(`Cảnh báo X: bỏ ảnh ${file} vì ${e.message}`);
    }
  }

  let firstId = "";
  let prevId = "";
  for (let i = 0; i < chunks.length; i++) {
    const payload = { text: chunks[i] };
    if (prevId) payload.reply = { in_reply_to_tweet_id: prevId };
    if (i === 0 && mediaIds.length) payload.media = { media_ids: mediaIds };
    const json = await xApi("POST", "/2/tweets", payload, access);
    const id = (json.data || {}).id || "";
    if (!id) throw new core.PostError(`X không trả về tweet id: ${JSON.stringify(json).slice(0, 300)}`);
    if (!firstId) firstId = id;
    prevId = id;
    if (chunks.length > 1) console.log(`X: đã đăng phần ${i + 1}/${chunks.length}`);
  }
  return { id: firstId, permalink: `https://x.com/i/web/status/${firstId}` };
}

module.exports = {
  publishX, me, client, maxChars, tokenData, accessToken, xApi, refreshToken,
};
