"use strict";

/** Facebook Page và Instagram (Instagram Graph API dùng Page/User token của Meta). */

const fs = require("node:fs");
const path = require("node:path");
const core = require("../core");
const { sleep } = require("../util");
const {
  jsonParse, providerError, request, envFirst,
  postImagePaths, fullText, publicImageUrls,
} = require("./common");

const FB_VERSION = process.env.FB_GRAPH_VERSION || "v27.0";
const GRAPH = (process.env.GRAPH_BASE || "https://graph.facebook.com").replace(/\/+$/, "");
const IG_MAX_CAPTION = 2200;

function fbPageId() {
  return envFirst("FB_PAGE_ID", "fb_page_id.txt");
}

function fbToken() {
  return envFirst("FB_TOKEN", "fb_token.txt");
}

function igToken() {
  return envFirst("IG_TOKEN", "ig_token.txt") || fbToken();
}

function igUserId() {
  return envFirst("IG_USER_ID", "ig_user_id.txt");
}

async function graphCall(method, apiPath, params, token, provider = "Facebook") {
  if (!token) throw new core.PostError(`Chưa cấu hình ${provider}: thiếu access token.`);
  const all = { ...(params || {}), access_token: token };
  let url = `${GRAPH}/${FB_VERSION}/${String(apiPath).replace(/^\//, "")}`;
  let data = null;
  if (method === "GET") {
    url += "?" + new URLSearchParams(all).toString();
  } else {
    data = new URLSearchParams(all);
  }
  const res = await request(method, url, data, data ? { "Content-Type": "application/x-www-form-urlencoded" } : {});
  const json = jsonParse(res.body, provider);
  if (res.status >= 400 || json.error) {
    throw new core.PostError(`${provider} báo lỗi (${res.status}): ${providerError(json, res)}`);
  }
  return json;
}

// ---------------------------------------------------------------- Facebook

async function publishFacebook(post) {
  const pageId = fbPageId();
  const token = fbToken();
  if (!pageId || !token) throw new core.PostError("Chưa cấu hình Facebook: cần fb_page_id.txt và fb_token.txt.");
  const text = fullText(post);
  const images = core.existingImages(core.splitImages(post.image)).slice(0, core.MAX_IMAGES);
  const urls = [];
  for (const name of images) {
    try {
      urls.push(await core.uploadTemp(path.join(core.IMAGE_DIR, name)));
    } catch (e) {
      console.warn(`Cảnh báo Facebook: bỏ ảnh ${name} vì ${e.message}`);
    }
  }

  let postId = "";
  if (!urls.length) {
    postId = (await graphCall("POST", `${pageId}/feed`, { message: text }, token)).id || "";
  } else if (urls.length === 1) {
    const res = await graphCall("POST", `${pageId}/photos`, { url: urls[0], message: text }, token);
    postId = res.post_id || res.id || "";
  } else {
    const mediaIds = [];
    for (const url of urls) {
      const r = await graphCall("POST", `${pageId}/photos`, { url, published: "false" }, token);
      mediaIds.push(r.id || "");
    }
    const params = { message: text };
    mediaIds.forEach((mediaId, i) => { params[`attached_media[${i}]`] = JSON.stringify({ media_fbid: mediaId }); });
    postId = (await graphCall("POST", `${pageId}/feed`, params, token)).id || "";
  }
  return { id: postId, permalink: postId ? `https://www.facebook.com/${postId}` : "" };
}

// ---------------------------------------------------------------- Instagram

async function discoverIgUserId(token) {
  const pageId = fbPageId();
  if (!pageId) {
    throw new core.PostError("Instagram cần ig_user_id.txt (ID tài khoản IG Business) hoặc fb_page_id.txt để tự dò.");
  }
  const r = await graphCall("GET", pageId, { fields: "instagram_business_account{id,username}" }, token, "Instagram");
  const ig = r.instagram_business_account || {};
  if (!ig.id) {
    throw new core.PostError(
      "Page Facebook chưa liên kết tài khoản Instagram Business/Creator. Vào Meta Business Suite để liên kết rồi thử lại."
    );
  }
  try {
    fs.writeFileSync(path.join(core.DATA_DIR, "ig_user_id.txt"), String(ig.id) + "\n", "utf8");
  } catch {
    // không ghi được cũng không sao
  }
  return String(ig.id);
}

async function resolvedIgUserId(token) {
  const configured = igUserId();
  return configured || discoverIgUserId(token);
}

async function waitContainer(containerId, token) {
  for (let i = 0; i < 90; i++) {
    const st = await graphCall("GET", containerId, { fields: "status_code,status" }, token, "Instagram");
    if (st.status_code === "FINISHED" || st.status_code === "PUBLISHED") return;
    if (st.status_code === "ERROR" || st.status_code === "EXPIRED") {
      throw new core.PostError(`Instagram xử lý media lỗi (${st.status_code}): ${st.status || "không rõ lý do"}`);
    }
    await sleep(i < 10 ? 2000 : 5000);
  }
  throw new core.PostError("Instagram xử lý media quá lâu, thử đăng lại sau.");
}

async function publishInstagram(post) {
  const token = igToken();
  if (!token) {
    throw new core.PostError("Chưa cấu hình Instagram: cần ig_token.txt (User token có instagram_content_publish) " +
      "hoặc fb_token.txt, kèm ig_user_id.txt hoặc fb_page_id.txt.");
  }
  const igId = await resolvedIgUserId(token);
  const caption = fullText(post);
  if (caption.length > IG_MAX_CAPTION) {
    throw new core.PostError(`Instagram giới hạn ${IG_MAX_CAPTION} ký tự, bài đang ${caption.length}.`);
  }

  let container;
  const video = post.video ? path.join(core.VIDEO_DIR, post.video) : null;
  if (video && fs.existsSync(video)) {
    const videoUrl = await core.uploadVideoTemp(video);
    container = await graphCall("POST", `${igId}/media`, {
      media_type: "REELS", video_url: videoUrl, caption, share_to_feed: "true",
    }, token, "Instagram");
  } else {
    const urls = await publicImageUrls(post, core.MAX_IMAGES);
    if (!urls.length) {
      throw new core.PostError("Instagram cần ít nhất 1 ảnh hoặc video trong bài.");
    }
    if (urls.length === 1) {
      container = await graphCall("POST", `${igId}/media`, { image_url: urls[0], caption }, token, "Instagram");
    } else {
      const children = [];
      for (const url of urls) {
        const child = await graphCall("POST", `${igId}/media`, { image_url: url, is_carousel_item: "true" }, token, "Instagram");
        await waitContainer(child.id, token);
        children.push(child.id);
      }
      container = await graphCall("POST", `${igId}/media`, {
        media_type: "CAROUSEL", children: children.join(","), caption,
      }, token, "Instagram");
    }
  }

  await waitContainer(container.id, token);
  const published = await graphCall("POST", `${igId}/media_publish`, { creation_id: container.id }, token, "Instagram");
  const mediaId = published.id || "";
  let permalink = "";
  if (mediaId) {
    try {
      const info = await graphCall("GET", mediaId, { fields: "permalink" }, token, "Instagram");
      permalink = info.permalink || "";
    } catch {
      // link chỉ để hiển thị, lỗi không ảnh hưởng bài đã đăng
    }
  }
  return { id: mediaId, permalink };
}

module.exports = {
  publishFacebook, publishInstagram,
  fbPageId, fbToken, igToken, igUserId, discoverIgUserId,
};
