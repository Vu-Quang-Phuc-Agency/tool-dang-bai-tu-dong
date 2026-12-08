"use strict";

/** TikTok: đưa video vào hộp thư nháp bằng Content Posting API (video.upload). */

const fs = require("node:fs");
const path = require("node:path");
const core = require("../core");
const { sleep } = require("../util");
const {
  readFirst, jsonFile, writeJson, request, jsonParse, providerError, envFirst, putChunks,
} = require("./common");

const TT_API = (process.env.TIKTOK_API_BASE || "https://open.tiktokapis.com").replace(/\/+$/, "");
const TT_TOKEN = TT_API + "/v2/oauth/token/";
const TT_INIT_INBOX = TT_API + "/v2/post/publish/inbox/video/init/";
const TT_STATUS = TT_API + "/v2/post/publish/status/fetch/";
const CHUNK_TT = 10 * 1024 * 1024;
const TT_MAX_SINGLE = 64 * 1024 * 1024;

function tiktokClient() {
  return [
    envFirst("TIKTOK_CLIENT_KEY", "tiktok_client_key.txt"),
    envFirst("TIKTOK_CLIENT_SECRET", "tiktok_client_secret.txt"),
  ];
}

function tiktokTokenData() {
  const data = jsonFile("tiktok_token.json");
  if (!data || !data.access_token) {
    throw new core.PostError("Chưa có tiktok_token.json. Chạy: node cli.js --auth tiktok");
  }
  return data;
}

async function tiktokAccessToken(data) {
  const expires = Number(data.expires_at || 0);
  if (expires > Date.now() / 1000 + 60 || !data.refresh_token) return data.access_token;
  const [key, secret] = tiktokClient();
  if (!key || !secret) return data.access_token;
  const body = new URLSearchParams({
    client_key: key,
    client_secret: secret,
    grant_type: "refresh_token",
    refresh_token: data.refresh_token,
  });
  const res = await request("POST", TT_TOKEN, body, { "Content-Type": "application/x-www-form-urlencoded" });
  const json = jsonParse(res.body, "TikTok");
  if (res.status >= 400 || !json.access_token) {
    throw new core.PostError(`Không làm mới được token TikTok: ${json.error_description || json.error}`);
  }
  for (const k of ["access_token", "refresh_token", "expires_in", "scope", "token_type"]) {
    if (json[k]) data[k] = json[k];
  }
  data.expires_at = Date.now() / 1000 + Number(json.expires_in || 86400);
  writeJson("tiktok_token.json", data);
  return data.access_token;
}

function tiktokChunks(size) {
  if (size <= TT_MAX_SINGLE) return [size, 1, [size]];
  const count = Math.ceil(size / CHUNK_TT);
  const sizes = new Array(count - 1).fill(CHUNK_TT);
  sizes.push(size - CHUNK_TT * (count - 1));
  return [CHUNK_TT, count, sizes];
}

async function publishTiktok(post) {
  const data = tiktokTokenData();
  const access = await tiktokAccessToken(data);
  const video = post.video;
  const filePath = video ? path.join(core.VIDEO_DIR, video) : null;
  if (!filePath || !fs.existsSync(filePath)) {
    throw new core.PostError("TikTok cần video: chọn video trong kho trước khi đăng.");
  }
  const size = fs.statSync(filePath).size;
  const [chunkSize, count, sizes] = tiktokChunks(size);
  const initBody = {
    source_info: { source: "FILE_UPLOAD", video_size: size, chunk_size: chunkSize, total_chunk_count: count },
  };
  const init = await request("POST", TT_INIT_INBOX, JSON.stringify(initBody),
    { Authorization: "Bearer " + access, "Content-Type": "application/json; charset=UTF-8" });
  const initJson = jsonParse(init.body, "TikTok");
  const errCode = (initJson.error || {}).code;
  if (init.status >= 400 || (errCode && errCode !== "ok")) {
    throw new core.PostError(`TikTok từ chối khởi tạo upload (${init.status}): ${providerError(initJson, init)}`);
  }
  const info = initJson.data || {};
  const publishId = info.publish_id || "";
  const uploadUrl = info.upload_url || "";
  if (!publishId || !uploadUrl) {
    throw new core.PostError(`TikTok không trả về publish_id/upload_url: ${JSON.stringify(initJson).slice(0, 300)}`);
  }
  console.log(`TikTok: đang tải ${video} (${(size / 1024 / 1024).toFixed(1)} MB) ...`);
  await putChunks(uploadUrl, filePath, chunkSize, "video/mp4", { "Content-Type": "video/mp4" }, [200, 201], sizes);

  for (let i = 0; i < 40; i++) {
    await sleep(3000);
    const st = await request("POST", TT_STATUS, JSON.stringify({ publish_id: publishId }),
      { Authorization: "Bearer " + access, "Content-Type": "application/json; charset=UTF-8" });
    const r = jsonParse(st.body, "TikTok");
    const d = r.data || {};
    if (d.status === "SEND_TO_USER_INBOX" || d.status === "PUBLISH_COMPLETE") {
      return { id: publishId, permalink: "" };
    }
    if (d.status === "FAILED") {
      throw new core.PostError(`TikTok xử lý video thất bại: ${d.fail_reason || "không rõ lý do"}`);
    }
  }
  throw new core.PostError("TikTok xử lý video quá lâu, kiểm tra hộp thư TikTok sau.");
}

module.exports = {
  publishTiktok, tiktokClient, tiktokTokenData, tiktokAccessToken,
};
