"use strict";

/**
 * Hàm dùng chung cho các module đăng bài trong lib/publishers/.
 */

const fs = require("node:fs");
const path = require("node:path");
const core = require("../core");

const USER_AGENT = "ThreadsStudio/1.2 (+qphucteam)";
const SEG = new Intl.Segmenter("vi", { granularity: "grapheme" });

let credentialCtx = null;
let credentialQueue = Promise.resolve();

function setCredentials(files, onChange) {
  const map = {};
  for (const [name, value] of Object.entries(files || {})) map[name] = String(value == null ? "" : value);
  credentialCtx = { files: map, onChange: typeof onChange === "function" ? onChange : null };
}

function clearCredentials() {
  credentialCtx = null;
}

function hasCredential(name) {
  return !!(credentialCtx && Object.prototype.hasOwnProperty.call(credentialCtx.files, name));
}

async function withCredentials(files, onChange, fn) {
  /** Khóa tuần tự để tài khoản nền tảng không đè cấu hình của nhau khi đăng song song. */
  const prev = credentialQueue;
  let release;
  credentialQueue = new Promise((resolve) => { release = resolve; });
  await prev;
  setCredentials(files, onChange);
  try {
    return await fn();
  } finally {
    clearCredentials();
    release();
  }
}

function readText(name) {
  if (hasCredential(name)) return credentialCtx.files[name];
  const file = path.join(core.DATA_DIR, name);
  if (!fs.existsSync(file)) return "";
  return fs.readFileSync(file, "utf8").replace(/^\uFEFF/, "");
}

function readFirst(name) {
  for (let line of readText(name).split(/\r?\n/)) {
    line = line.trim();
    if (line && !line.startsWith("#")) return line;
  }
  return "";
}

function envFirst(envName, fileName) {
  if (hasCredential(fileName)) return readFirst(fileName);
  return process.env[envName] || readFirst(fileName);
}

function jsonFile(name) {
  if (hasCredential(name)) {
    try {
      return JSON.parse(credentialCtx.files[name].replace(/^\uFEFF/, ""));
    } catch {
      return null;
    }
  }
  const file = path.join(core.DATA_DIR, name);
  if (!fs.existsSync(file)) return null;
  try {
    return JSON.parse(fs.readFileSync(file, "utf8").replace(/^\uFEFF/, ""));
  } catch {
    return null;
  }
}

function writeJson(name, data) {
  const text = JSON.stringify(data, null, 2);
  if (hasCredential(name)) {
    credentialCtx.files[name] = text;
    if (credentialCtx.onChange) {
      try {
        credentialCtx.onChange(name, text);
      } catch (e) {
        console.warn(`Không lưu được token mới cho ${name}: ${e.message}`);
      }
    }
    return;
  }
  try {
    fs.writeFileSync(path.join(core.DATA_DIR, name), text, "utf8");
  } catch {
    // không ghi được cũng không chặn việc đăng
  }
}

async function request(method, url, data = null, headers = {}, timeout = 120000) {
  try {
    const res = await fetch(url, {
      method,
      body: data,
      headers: { "User-Agent": USER_AGENT, ...(headers || {}) },
      signal: AbortSignal.timeout(timeout),
    });
    const body = Buffer.from(await res.arrayBuffer());
    return { status: res.status, headers: res.headers, body };
  } catch (e) {
    let host = url;
    try { host = new URL(url).host; } catch { /* giữ nguyên url */ }
    throw new core.PostError(`Không kết nối được ${host}: ${e.message}`);
  }
}

function jsonParse(raw, provider) {
  try {
    return JSON.parse(raw.toString("utf8"));
  } catch {
    throw new core.PostError(`${provider} trả về dữ liệu không phải JSON: ${raw.toString("utf8").slice(0, 200)}`);
  }
}

function providerError(json, res) {
  if (!json) return `HTTP ${res.status}`;
  const err = json.error;
  if (err && typeof err === "object") {
    const msg = err.message || err.error_user_msg || err.description || err.code;
    if (msg) return String(msg).slice(0, 400);
  }
  if (err) return String(err).slice(0, 400);
  if (Array.isArray(json.errors) && json.errors.length) {
    return json.errors.map((e) => e.message || e.detail || e.title || JSON.stringify(e)).join("; ").slice(0, 400);
  }
  for (const k of ["error_description", "message", "detail", "title", "description"]) {
    if (json[k]) return String(json[k]).slice(0, 400);
  }
  return `HTTP ${res.status}`;
}

function firstLine(text) {
  for (let line of String(text || "").split(/\r?\n/)) {
    line = line.trim();
    if (line) return line;
  }
  return "";
}

function postImageNames(post) {
  return core.existingImages(core.splitImages(post.image));
}

function postImagePaths(post) {
  return postImageNames(post).map((n) => path.join(core.IMAGE_DIR, n));
}

function postVideoPath(post) {
  if (!post.video) return null;
  const file = path.join(core.VIDEO_DIR, post.video);
  return fs.existsSync(file) ? file : null;
}

function postParts(post) {
  /** Bài chính + các phần chuỗi bài (nếu có). */
  let parts = [];
  if (Array.isArray(post.parts)) parts = post.parts;
  else if (post.thread_parts) parts = core.splitParts(post.thread_parts);
  return [post.text, ...parts].map((p) => String(p || "").trim()).filter(Boolean);
}

function fullText(post, sep = "\n\n") {
  return postParts(post).join(sep);
}

async function publicImageUrls(post, max = 10) {
  const urls = [];
  for (const file of postImagePaths(post).slice(0, max)) {
    try {
      urls.push(await core.uploadTemp(file));
    } catch (e) {
      console.warn(`Bỏ ảnh ${path.basename(file)}: ${e.message}`);
    }
  }
  return urls;
}

async function publicVideoUrl(post) {
  const file = postVideoPath(post);
  return file ? core.uploadVideoTemp(file) : "";
}

async function putChunks(url, filePath, chunkSize, contentType, headers = {}, ok = [200, 201], fixedSizes = null) {
  /** PUT file theo từng đoạn, hỗ trợ 308 (resumable) và Content-Range. */
  const total = fs.statSync(filePath).size;
  const fd = fs.openSync(filePath, "r");
  let start = 0;
  let index = 0;
  try {
    while (start < total) {
      const length = fixedSizes ? fixedSizes[index] : Math.min(chunkSize, total - start);
      const buf = Buffer.alloc(length);
      const read = fs.readSync(fd, buf, 0, length, start);
      const data = read === length ? buf : buf.subarray(0, read);
      if (!data.length) break;
      const end = start + data.length - 1;
      const res = await fetch(url, {
        method: "PUT",
        body: data,
        headers: {
          ...headers,
          "Content-Type": contentType,
          "Content-Range": `bytes ${start}-${end}/${total}`,
        },
        signal: AbortSignal.timeout(300000),
      });
      const body = Buffer.from(await res.arrayBuffer());
      if (ok.includes(res.status) || (res.status === 206 && end + 1 >= total)) return body;
      if (res.status === 206 || res.status === 308) {
        start = end + 1;
        index++;
        continue;
      }
      throw new core.PostError(`Máy chủ từ chối file tải lên (HTTP ${res.status}): ${body.toString("utf8").slice(0, 300)}`);
    }
  } catch (e) {
    if (e instanceof core.PostError) throw e;
    throw new core.PostError(`Tải file lên thất bại: ${e.message}`);
  } finally {
    fs.closeSync(fd);
  }
  throw new core.PostError("Tải file lên không hoàn tất.");
}

function graphemes(text) {
  const out = [];
  for (const s of SEG.segment(String(text || ""))) out.push(s.segment);
  return out;
}

function graphemeLength(text) {
  let n = 0;
  for (const _ of SEG.segment(String(text || ""))) n++;
  return n;
}

function hardSplit(word, limit) {
  const pieces = [];
  let cur = "";
  for (const g of graphemes(word)) {
    if (graphemeLength(cur + g) > limit) {
      if (cur) pieces.push(cur);
      cur = g;
    } else {
      cur += g;
    }
  }
  if (cur) pieces.push(cur);
  return pieces;
}

function chunkText(text, limit, maxChunks = 25) {
  /** Chia text thành các đoạn không quá limit grapheme, ưu tiên xuống dòng rồi tới khoảng trắng. */
  limit = Math.max(1, Number(limit) || 1);
  const raw = String(text || "").replace(/\r\n/g, "\n").trim();
  if (!raw) return [""];
  if (graphemeLength(raw) <= limit) return [raw];

  const tokens = [];
  const lines = raw.split("\n");
  for (let li = 0; li < lines.length; li++) {
    if (li > 0) tokens.push({ sep: "\n" });
    const words = lines[li].split(/[ \t]+/).filter(Boolean);
    for (let wi = 0; wi < words.length; wi++) {
      if (wi > 0) tokens.push({ sep: " " });
      tokens.push({ word: words[wi] });
    }
  }

  const chunks = [];
  let cur = "";
  let sep = "";
  const flush = () => {
    if (cur.trim()) chunks.push(cur.trim());
    cur = "";
    sep = "";
  };
  for (const tok of tokens) {
    if (tok.sep !== undefined) {
      if (cur) sep = tok.sep;
      continue;
    }
    const word = tok.word;
    const candidate = cur ? cur + sep + word : word;
    if (graphemeLength(candidate) <= limit) {
      cur = candidate;
      sep = "";
      continue;
    }
    if (cur) flush();
    if (graphemeLength(word) <= limit) {
      cur = word;
      sep = "";
      continue;
    }
    const pieces = hardSplit(word, limit);
    for (const piece of pieces.slice(0, -1)) chunks.push(piece);
    cur = pieces[pieces.length - 1] || "";
    sep = "";
  }
  flush();
  if (chunks.length > maxChunks) {
    throw new core.PostError(`Nội dung cần ${chunks.length} phần, vượt giới hạn ${maxChunks} phần của tool. Rút ngắn bài rồi thử lại.`);
  }
  return chunks;
}

function escapeLinkedIn(text) {
  return String(text || "").replace(/[\\<>#~@|{}\[\]()*_]/g, (c) => "\\" + c);
}

function buildFacets(text) {
  /** Facet link/hashtag cho Bluesky, offset tính bằng byte UTF-8. */
  const facets = [];
  const re = /(https?:\/\/[^\s<>"']+)|(#[\p{L}\p{N}_]+)/gu;
  let m;
  while ((m = re.exec(text)) !== null) {
    const start = m.index;
    const end = start + m[0].length;
    const byteStart = Buffer.byteLength(text.slice(0, start), "utf8");
    const byteEnd = byteStart + Buffer.byteLength(m[0], "utf8");
    if (m[1]) {
      facets.push({
        index: { byteStart, byteEnd },
        features: [{ $type: "app.bsky.richtext.facet#link", uri: m[1] }],
      });
    } else {
      facets.push({
        index: { byteStart, byteEnd },
        features: [{ $type: "app.bsky.richtext.facet#tag", tag: m[0].slice(1) }],
      });
    }
  }
  return facets;
}

module.exports = {
  USER_AGENT, readText, readFirst, envFirst, jsonFile, writeJson,
  setCredentials, clearCredentials, hasCredential, withCredentials,
  request, jsonParse, providerError, firstLine,
  postImageNames, postImagePaths, postVideoPath, postParts, fullText,
  publicImageUrls, publicVideoUrl,
  graphemes, graphemeLength, chunkText, escapeLinkedIn, buildFacets,
  putChunks,
};
