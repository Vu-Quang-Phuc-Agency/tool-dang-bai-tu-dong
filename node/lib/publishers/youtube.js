"use strict";

/** YouTube: tải video lên kênh bằng OAuth đã cấp qua `node cli.js --auth youtube`. */

const fs = require("node:fs");
const path = require("node:path");
const core = require("../core");
const { jsonFile, writeJson, request, jsonParse, providerError, putChunks, fullText } = require("./common");

const YT_UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos";
const YT_TOKEN = "https://oauth2.googleapis.com/token";
const CHUNK_YT = 8 * 1024 * 1024;

function youtubeTokenData() {
  const data = jsonFile("youtube_token.json");
  const secret = jsonFile("youtube_client_secret.json");
  if (!data) throw new core.PostError("Chưa có youtube_token.json. Chạy: node cli.js --auth youtube");
  if (secret) {
    const block = secret.installed || secret.web || {};
    if (!data.client_id) data.client_id = block.client_id || "";
    if (!data.client_secret) data.client_secret = block.client_secret || "";
  }
  if (!data.client_id || !data.client_secret) {
    throw new core.PostError("youtube_token.json thiếu client_id/client_secret.");
  }
  return data;
}

async function youtubeAccessToken(data) {
  const expires = Number(data.expires_at || 0);
  if (data.access_token && expires > Date.now() / 1000 + 60) return data.access_token;
  const refresh = data.refresh_token;
  if (!refresh) throw new core.PostError("youtube_token.json thiếu refresh_token. Chạy lại: node cli.js --auth youtube");
  const body = new URLSearchParams({
    client_id: data.client_id,
    client_secret: data.client_secret,
    refresh_token: refresh,
    grant_type: "refresh_token",
  });
  const res = await request("POST", YT_TOKEN, body, { "Content-Type": "application/x-www-form-urlencoded" });
  const json = jsonParse(res.body, "YouTube");
  if (res.status >= 400 || json.error) {
    throw new core.PostError(`Không làm mới được token YouTube: ${json.error_description || json.error}`);
  }
  data.access_token = json.access_token;
  data.expires_at = Date.now() / 1000 + Number(json.expires_in || 3600);
  writeJson("youtube_token.json", data);
  return data.access_token;
}

async function publishYoutube(post) {
  const data = youtubeTokenData();
  const access = await youtubeAccessToken(data);
  const video = post.video;
  const filePath = video ? path.join(core.VIDEO_DIR, video) : null;
  if (!filePath || !fs.existsSync(filePath)) {
    throw new core.PostError("YouTube cần video: chọn video trong kho trước khi đăng.");
  }
  const text = fullText(post);
  const title = (text.split(/\r?\n/).map((l) => l.trim()).find(Boolean) || "Threads Studio").slice(0, 100);
  const meta = {
    snippet: {
      title,
      description: text.slice(0, 5000),
      categoryId: process.env.YOUTUBE_CATEGORY_ID || "22",
    },
    status: { privacyStatus: process.env.YOUTUBE_PRIVACY || "public" },
  };
  const size = fs.statSync(filePath).size;
  const res = await request(
    "POST",
    YT_UPLOAD + "?uploadType=resumable&part=snippet,status",
    JSON.stringify(meta),
    {
      Authorization: "Bearer " + access,
      "Content-Type": "application/json; charset=UTF-8",
      "X-Upload-Content-Length": String(size),
      "X-Upload-Content-Type": "video/*",
    }
  );
  if (res.status !== 200 && res.status !== 201) {
    throw new core.PostError(`YouTube từ chối khởi tạo upload (${res.status}): ${providerError(jsonParse(res.body, "YouTube"), res)}`);
  }
  const location = res.headers.get("location");
  if (!location) throw new core.PostError("YouTube không trả về URL upload.");
  console.log(`YouTube: đang tải ${video} (${(size / 1024 / 1024).toFixed(1)} MB) ...`);
  const body = await putChunks(location, filePath, CHUNK_YT, "video/*");
  const json = jsonParse(body, "YouTube");
  const videoId = json.id || "";
  if (!videoId) throw new core.PostError(`YouTube không trả về video id: ${JSON.stringify(json).slice(0, 300)}`);
  return { id: videoId, permalink: `https://youtu.be/${videoId}` };
}

module.exports = { publishYoutube, youtubeTokenData, youtubeAccessToken };
