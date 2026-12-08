"use strict";

/** Bluesky: đăng bài qua AT Protocol, tự chia chuỗi và gắn tối đa 4 ảnh. */

const fs = require("node:fs");
const sharp = require("sharp");
const core = require("../core");
const {
  envFirst, request, jsonParse, providerError, fullText, chunkText, buildFacets,
  postImagePaths,
} = require("./common");

const TEXT_LIMIT = 300;
const MAX_IMAGES = 4;
const MAX_IMAGE_BYTES = 1000000;

function pds() {
  return (envFirst("BLUESKY_PDS", "bluesky_pds.txt") || "https://bsky.social").replace(/\/+$/, "");
}

function credentials() {
  return {
    identifier: envFirst("BLUESKY_HANDLE", "bluesky_handle.txt"),
    password: envFirst("BLUESKY_APP_PASSWORD", "bluesky_app_password.txt"),
  };
}

async function bskyApi(method, nsid, body, jwt = "", contentType = "application/json") {
  const base = pds();
  const payload = body === null || body === undefined
    ? null
    : (Buffer.isBuffer(body) || body instanceof Uint8Array ? body : JSON.stringify(body));
  const headers = {};
  if (jwt) headers.Authorization = "Bearer " + jwt;
  if (payload && !Buffer.isBuffer(payload)) headers["Content-Type"] = contentType;
  else if (Buffer.isBuffer(payload)) headers["Content-Type"] = contentType;
  const res = await request(method, `${base}/xrpc/${nsid}`, payload, headers, 120000);
  const text = res.body.toString("utf8");
  let json = {};
  if (text.trim()) {
    try { json = JSON.parse(text); } catch { json = {}; }
  }
  if (res.status >= 400) {
    throw new core.PostError(`Bluesky báo lỗi (${res.status}): ${providerError(json, res)}`);
  }
  return json;
}

async function createSession() {
  const { identifier, password } = credentials();
  if (!identifier || !password) {
    throw new core.PostError("Chưa cấu hình Bluesky: cần bluesky_handle.txt và bluesky_app_password.txt.");
  }
  const json = await bskyApi("POST", "com.atproto.server.createSession", { identifier, password });
  if (!json.accessJwt || !json.did) throw new core.PostError("Bluesky không trả về accessJwt/did.");
  return json;
}

async function uploadImage(jwt, filePath) {
  let data = await sharp(filePath)
    .rotate()
    .resize({ width: 1600, height: 1600, fit: "inside", withoutEnlargement: true })
    .flatten({ background: "#ffffff" })
    .jpeg({ quality: 88 })
    .toBuffer();
  if (data.length > MAX_IMAGE_BYTES) data = await sharp(data).jpeg({ quality: 70 }).toBuffer();
  if (data.length > MAX_IMAGE_BYTES) {
    throw new core.PostError(`Ảnh ${filePath.split("/").pop()} vẫn lớn hơn 1MB sau khi nén, Bluesky không nhận.`);
  }
  const json = await bskyApi("POST", "com.atproto.repo.uploadBlob", data, jwt, "image/jpeg");
  if (!json.blob) throw new core.PostError("Bluesky không trả về blob ảnh.");
  return json.blob;
}

function postLink(session, uri) {
  const m = String(uri).match(/^at:\/\/([^/]+)\/app\.bsky\.feed\.post\/([^/]+)$/);
  if (!m) return "";
  const who = session.handle || session.did || m[1];
  return `https://bsky.app/profile/${who}/post/${m[2]}`;
}

async function publishBluesky(post) {
  const session = await createSession();
  const jwt = session.accessJwt;
  const images = [];
  for (const file of postImagePaths(post).slice(0, MAX_IMAGES)) {
    try {
      images.push({ alt: "", image: await uploadImage(jwt, file) });
    } catch (e) {
      console.warn(`Cảnh báo Bluesky: bỏ ảnh ${file.split("/").pop()} vì ${e.message}`);
    }
  }
  const chunks = chunkText(fullText(post), TEXT_LIMIT, 10);
  let first = null;
  let root = null;
  let parent = null;
  for (let i = 0; i < chunks.length; i++) {
    const text = chunks[i];
    const record = {
      $type: "app.bsky.feed.post",
      text,
      createdAt: new Date().toISOString(),
    };
    const facets = buildFacets(text);
    if (facets.length) record.facets = facets;
    if (i === 0 && images.length) {
      record.embed = { $type: "app.bsky.embed.images", images };
    }
    if (parent) record.reply = { root, parent };
    const json = await bskyApi("POST", "com.atproto.repo.createRecord", {
      repo: session.did,
      collection: "app.bsky.feed.post",
      record,
    }, jwt);
    if (!json.uri) throw new core.PostError(`Bluesky không trả về uri: ${JSON.stringify(json).slice(0, 300)}`);
    const ref = { uri: json.uri, cid: json.cid || "" };
    if (!first) {
      first = ref;
      root = ref;
    }
    parent = ref;
  }
  return { id: first.uri, permalink: postLink(session, first.uri) };
}

async function info() {
  const session = await createSession();
  return { did: session.did, handle: session.handle, pds: pds() };
}

function limit() {
  return TEXT_LIMIT;
}

module.exports = {
  publishBluesky, createSession, info, pds, credentials, bskyApi, limit,
  TEXT_LIMIT, MAX_IMAGES, MAX_IMAGE_BYTES,
};
