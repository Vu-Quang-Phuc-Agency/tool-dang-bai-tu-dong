"use strict";

/** Pinterest: tạo Pin ảnh trên board đã cấu hình (Pinterest API v5). */

const core = require("../core");
const {
  envFirst, jsonFile, writeJson, request, jsonParse, providerError, hasCredential,
  postImagePaths, fullText, firstLine,
} = require("./common");

const API = (process.env.PINTEREST_API_BASE || "https://api.pinterest.com").replace(/\/+$/, "");
const AUTHORIZE_URL = process.env.PINTEREST_AUTH_URL || "https://www.pinterest.com/oauth/";
const TOKEN_URL = process.env.PINTEREST_TOKEN_URL || API + "/v5/oauth/token";
const SCOPES = process.env.PINTEREST_SCOPES || "boards:read,boards:write,pins:read,pins:write,user_accounts:read";

function client() {
  return {
    id: envFirst("PINTEREST_CLIENT_ID", "pinterest_client_id.txt"),
    secret: envFirst("PINTEREST_CLIENT_SECRET", "pinterest_client_secret.txt"),
  };
}

function boardId() {
  return envFirst("PINTEREST_BOARD_ID", "pinterest_board_id.txt");
}

function tokenData() {
  const data = jsonFile("pinterest_token.json") || {};
  if (!hasCredential("pinterest_token.json") && process.env.PINTEREST_ACCESS_TOKEN) data.access_token = process.env.PINTEREST_ACCESS_TOKEN;
  const { id, secret } = client();
  if (id && !data.client_id) data.client_id = id;
  if (secret && !data.client_secret) data.client_secret = secret;
  return data;
}

function basicAuth(clientId, secret) {
  return { Authorization: "Basic " + Buffer.from(`${clientId}:${secret}`).toString("base64") };
}

async function refreshToken(data) {
  const clientId = data.client_id || client().id;
  const secret = data.client_secret || client().secret;
  if (!clientId || !secret || !data.refresh_token) return "";
  const body = new URLSearchParams({
    grant_type: "refresh_token",
    refresh_token: data.refresh_token,
    continuous_refresh: "true",
  });
  const res = await request("POST", TOKEN_URL, body, {
    "Content-Type": "application/x-www-form-urlencoded",
    ...basicAuth(clientId, secret),
  });
  const json = jsonParse(res.body, "Pinterest");
  if (res.status >= 400 || !json.access_token) {
    throw new core.PostError(`Không làm mới được token Pinterest: ${providerError(json, res)}`);
  }
  data.access_token = json.access_token;
  if (json.refresh_token) data.refresh_token = json.refresh_token;
  data.expires_at = Date.now() / 1000 + Number(json.expires_in || 2592000);
  writeJson("pinterest_token.json", data);
  return data.access_token;
}

async function accessToken() {
  const data = tokenData();
  const expires = Number(data.expires_at || 0);
  if (data.access_token && (!expires || expires > Date.now() / 1000 + 60)) return data.access_token;
  const refreshed = await refreshToken(data);
  if (refreshed) return refreshed;
  if (data.access_token) return data.access_token;
  throw new core.PostError("Chưa có token Pinterest. Chạy: node cli.js --auth pinterest");
}

async function api(method, apiPath, body, access) {
  const res = await request(
    method,
    API + apiPath,
    body === undefined ? null : JSON.stringify(body),
    {
      Authorization: "Bearer " + access,
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
    }
  );
  const text = res.body.toString("utf8");
  let json = {};
  if (text.trim()) {
    try { json = JSON.parse(text); } catch { json = {}; }
  }
  if (res.status >= 400) {
    throw new core.PostError(`Pinterest báo lỗi (${res.status}): ${providerError(json, res)}`);
  }
  return json;
}

async function listBoards(access) {
  const json = await api("GET", "/v5/boards?page_size=100", undefined, access);
  return (json.items || []).map((b) => ({ id: String(b.id), name: b.name || "" }));
}

async function publishPinterest(post) {
  const access = await accessToken();
  const board = boardId();
  if (!board) {
    throw new core.PostError("Chưa có pinterest_board_id.txt. Chạy: node cli.js --auth pinterest để xem ID board.");
  }
  const images = postImagePaths(post);
  if (!images.length) throw new core.PostError("Pinterest cần ít nhất 1 ảnh trong bài.");
  const url = await core.uploadTemp(images[0]);
  const text = fullText(post);
  const title = firstLine(text).slice(0, 100) || "Threads Studio";
  const body = {
    board_id: String(board),
    title,
    description: text.slice(0, 800),
    alt_text: title.slice(0, 500),
    media_source: { source_type: "image_url", url },
  };
  const json = await api("POST", "/v5/pins", body, access);
  const id = json.id ? String(json.id) : "";
  if (!id) throw new core.PostError(`Pinterest không trả về pin id: ${JSON.stringify(json).slice(0, 300)}`);
  return { id, permalink: `https://www.pinterest.com/pin/${id}/` };
}

module.exports = {
  publishPinterest, client, boardId, tokenData, accessToken, listBoards, api,
  AUTHORIZE_URL, TOKEN_URL, SCOPES,
};
