"use strict";

/** LinkedIn: đăng bài cá nhân (text + 1 ảnh) qua Posts API. */

const core = require("../core");
const {
  envFirst, jsonFile, writeJson, request, jsonParse, providerError, hasCredential,
  postImagePaths, fullText, escapeLinkedIn, firstLine,
} = require("./common");

const API = (process.env.LINKEDIN_API_BASE || "https://api.linkedin.com").replace(/\/+$/, "");
const AUTHORIZE_URL = process.env.LINKEDIN_AUTH_URL || "https://www.linkedin.com/oauth/v2/authorization";
const TOKEN_URL = process.env.LINKEDIN_TOKEN_URL || "https://www.linkedin.com/oauth/v2/accessToken";
const USERINFO_URL = process.env.LINKEDIN_USERINFO_URL || API + "/v2/userinfo";
const SCOPES = process.env.LINKEDIN_SCOPES || "openid profile w_member_social";
const VERSION = process.env.LINKEDIN_VERSION || "202611";
const MAX_CHARS = 3000;

function client() {
  return {
    id: envFirst("LINKEDIN_CLIENT_ID", "linkedin_client_id.txt"),
    secret: envFirst("LINKEDIN_CLIENT_SECRET", "linkedin_client_secret.txt"),
  };
}

function tokenData() {
  const data = jsonFile("linkedin_token.json") || {};
  if (!hasCredential("linkedin_token.json") && process.env.LINKEDIN_ACCESS_TOKEN) data.access_token = process.env.LINKEDIN_ACCESS_TOKEN;
  const { id, secret } = client();
  if (id && !data.client_id) data.client_id = id;
  if (secret && !data.client_secret) data.client_secret = secret;
  return data;
}

async function refreshToken(data) {
  if (!data.refresh_token || !data.client_id || !data.client_secret) return "";
  const body = new URLSearchParams({
    grant_type: "refresh_token",
    refresh_token: data.refresh_token,
    client_id: data.client_id,
    client_secret: data.client_secret,
  });
  const res = await request("POST", TOKEN_URL, body, { "Content-Type": "application/x-www-form-urlencoded" });
  const json = jsonParse(res.body, "LinkedIn");
  if (res.status >= 400 || !json.access_token) {
    throw new core.PostError(`Không làm mới được token LinkedIn: ${providerError(json, res)}`);
  }
  data.access_token = json.access_token;
  if (json.refresh_token) data.refresh_token = json.refresh_token;
  data.expires_at = Date.now() / 1000 + Number(json.expires_in || 5184000);
  writeJson("linkedin_token.json", data);
  return data.access_token;
}

async function accessToken() {
  const data = tokenData();
  const expires = Number(data.expires_at || 0);
  if (data.access_token && (!expires || expires > Date.now() / 1000 + 60)) return data.access_token;
  const refreshed = await refreshToken(data);
  if (refreshed) return refreshed;
  if (data.access_token) return data.access_token;
  throw new core.PostError("Chưa có token LinkedIn. Chạy: node cli.js --auth linkedin");
}

function headers(access, json = false) {
  return {
    Authorization: "Bearer " + access,
    "LinkedIn-Version": VERSION,
    "X-Restli-Protocol-Version": "2.0.0",
    ...(json ? { "Content-Type": "application/json" } : {}),
  };
}

async function liApi(method, apiPath, body, access) {
  const res = await request(
    method,
    API + apiPath,
    body === undefined ? null : JSON.stringify(body),
    headers(access, body !== undefined),
    120000
  );
  const text = res.body.toString("utf8");
  let json = {};
  if (text.trim()) {
    try { json = JSON.parse(text); } catch { json = {}; }
  }
  if (res.status >= 400) {
    throw new core.PostError(`LinkedIn báo lỗi (${res.status}): ${providerError(json, res)}`);
  }
  return { json, headers: res.headers, status: res.status };
}

async function personUrn(access) {
  const data = tokenData();
  if (data.author_urn) return data.author_urn;
  const res = await request("GET", USERINFO_URL, null, { Authorization: "Bearer " + access });
  const json = jsonParse(res.body, "LinkedIn");
  if (res.status >= 400 || !json.sub) {
    throw new core.PostError(`Không lấy được LinkedIn member id (${res.status}): ${providerError(json, res)}`);
  }
  data.author_urn = `urn:li:person:${json.sub}`;
  data.name = json.name || "";
  writeJson("linkedin_token.json", data);
  return data.author_urn;
}

async function uploadImage(access, author, filePath) {
  const init = await liApi("POST", "/rest/images?action=initializeUpload", {
    initializeUploadRequest: { owner: author },
  }, access);
  const value = init.json.value || {};
  if (!value.uploadUrl || !value.image) {
    throw new core.PostError(`LinkedIn không trả về URL upload ảnh: ${JSON.stringify(init.json).slice(0, 300)}`);
  }
  const data = await core.prepareImage(filePath);
  const res = await request("PUT", value.uploadUrl, data, {
    Authorization: "Bearer " + access,
    "Content-Type": "application/octet-stream",
  }, 300000);
  if (res.status < 200 || res.status >= 300) {
    throw new core.PostError(`LinkedIn từ chối tải ảnh (${res.status}): ${res.body.toString("utf8").slice(0, 300)}`);
  }
  return value.image;
}

async function publishLinkedIn(post) {
  const access = await accessToken();
  const author = await personUrn(access);
  const raw = fullText(post);
  if (raw.length > MAX_CHARS) {
    throw new core.PostError(`LinkedIn giới hạn ${MAX_CHARS} ký tự, bài đang ${raw.length}.`);
  }
  const body = {
    author,
    commentary: escapeLinkedIn(raw),
    visibility: process.env.LINKEDIN_VISIBILITY || "PUBLIC",
    distribution: { feedDistribution: "MAIN_FEED", targetEntities: [], thirdPartyDistributionChannels: [] },
    lifecycleState: "PUBLISHED",
    isReshareDisabledByAuthor: false,
  };
  const images = postImagePaths(post);
  if (images.length) {
    const imageUrn = await uploadImage(access, author, images[0]);
    body.content = { media: { id: imageUrn, altText: firstLine(post.text).slice(0, 300) } };
  }
  const res = await liApi("POST", "/rest/posts", body, access);
  const id = res.headers.get("x-restli-id") || res.json.id || "";
  if (!id) throw new core.PostError(`LinkedIn không trả về post id: ${JSON.stringify(res.json).slice(0, 300)}`);
  return { id, permalink: `https://www.linkedin.com/feed/update/${id}/` };
}

module.exports = {
  publishLinkedIn, client, tokenData, accessToken, personUrn, liApi,
  AUTHORIZE_URL, TOKEN_URL, USERINFO_URL, SCOPES, VERSION,
};
