"use strict";

/**
 * Registry 13 nền tảng: trạng thái cấu hình, kiểm tra điều kiện duyệt và điều phối đăng bài.
 * Threads do core.js tự đăng; các nền tảng còn lại nằm trong lib/publishers/.
 */

const core = require("./core");
const PLATFORMS = require("./platformKeys");
const { jsonFile, chunkText, graphemeLength } = require("./publishers/common");
const meta = require("./publishers/meta");
const youtube = require("./publishers/youtube");
const tiktok = require("./publishers/tiktok");
const x = require("./publishers/x");
const linkedin = require("./publishers/linkedin");
const pinterest = require("./publishers/pinterest");
const telegram = require("./publishers/telegram");
const discord = require("./publishers/discord");
const mastodon = require("./publishers/mastodon");
const bluesky = require("./publishers/bluesky");
const webhook = require("./publishers/webhook");

const LABELS = {
  threads: "Threads",
  facebook: "Facebook Page",
  instagram: "Instagram",
  x: "X (Twitter)",
  linkedin: "LinkedIn",
  pinterest: "Pinterest",
  youtube: "YouTube",
  tiktok: "TikTok",
  telegram: "Telegram",
  discord: "Discord",
  mastodon: "Mastodon",
  bluesky: "Bluesky",
  webhook: "Webhook (n8n/Make/Zapier)",
};

const NEEDS = {
  threads: "",
  facebook: "",
  instagram: "media",
  x: "",
  linkedin: "",
  pinterest: "image",
  youtube: "video",
  tiktok: "video",
  telegram: "",
  discord: "",
  mastodon: "",
  bluesky: "",
  webhook: "",
};

function needText(need) {
  if (need === "video") return "Cần video.";
  if (need === "image") return "Cần ít nhất 1 ảnh.";
  if (need === "media") return "Cần ít nhất 1 ảnh hoặc video.";
  return "";
}

function platformStatus() {
  const xToken = x.tokenData();
  const liToken = linkedin.tokenData();
  const pinToken = pinterest.tokenData();
  const pinBoard = pinterest.boardId();
  const ytSecret = jsonFile("youtube_client_secret.json");
  const ytToken = jsonFile("youtube_token.json");
  const [ttKey, ttSecret] = tiktok.tiktokClient();
  const ttToken = jsonFile("tiktok_token.json");
  const mastodonInstance = mastodon.instance();
  const mastodonToken = mastodon.token();
  const bsky = bluesky.credentials();
  const webhookUrl = webhook.webhookUrl();
  const discordUrl = discord.webhookUrl();
  const confirmations = {
    threads: {
      configured: !!core.readToken(),
      files: ["token.txt"],
      note: "Dùng token/tài khoản Threads hiện có trong tab Tài khoản.",
    },
    facebook: {
      configured: !!(meta.fbPageId() && meta.fbToken()),
      files: ["fb_page_id.txt", "fb_token.txt"],
      note: "Cần Page ID và Page access token dài hạn. Ảnh được tải lên ImgBB/Litterbox để Facebook lấy về.",
    },
    instagram: {
      configured: !!(meta.igToken() && (meta.igUserId() || meta.fbPageId())),
      files: ["ig_user_id.txt", "ig_token.txt", "fb_page_id.txt", "fb_token.txt"],
      note: "Tài khoản Instagram Business/Creator phải liên kết Facebook Page. " +
        "Có thể dùng ig_token.txt hoặc fb_token.txt; ig_user_id.txt có thể tự dò nếu đã có Page ID. " +
        "Video đăng dạng Reels, nhiều ảnh đăng dạng carousel.",
    },
    x: {
      configured: !!(xToken.access_token || xToken.refresh_token),
      files: ["x_client_id.txt", "x_client_secret.txt", "x_token.json"],
      note: "Tạo token bằng: node cli.js --auth x. Bài dài tự chia thành chuỗi reply.",
    },
    linkedin: {
      configured: !!(liToken.access_token || liToken.refresh_token),
      files: ["linkedin_client_id.txt", "linkedin_client_secret.txt", "linkedin_token.json"],
      note: "Tạo token bằng: node cli.js --auth linkedin. Bài dài quá 3000 ký tự sẽ bị chặn.",
    },
    pinterest: {
      configured: !!((pinToken.access_token || pinToken.refresh_token) && pinBoard),
      files: ["pinterest_client_id.txt", "pinterest_client_secret.txt", "pinterest_token.json", "pinterest_board_id.txt"],
      note: "Tạo token và chọn board bằng: node cli.js --auth pinterest. Chỉ đăng ảnh (Pin).",
    },
    youtube: {
      configured: !!(ytSecret && ytToken && (ytToken.refresh_token || ytToken.access_token)),
      files: ["youtube_client_secret.json", "youtube_token.json"],
      note: "Chỉ đăng video. Tạo token bằng: node cli.js --auth youtube",
    },
    tiktok: {
      configured: !!(ttKey && ttSecret && ttToken && ttToken.access_token),
      files: ["tiktok_client_key.txt", "tiktok_client_secret.txt", "tiktok_token.json"],
      note: "Đăng video dạng bản nháp vào hộp thư TikTok (video.upload), người dùng mở app TikTok để đăng. " +
        "Tạo token bằng: node cli.js --auth tiktok",
    },
    telegram: {
      configured: !!(telegram.botToken() && telegram.chatId()),
      files: ["telegram_bot_token.txt", "telegram_chat_id.txt"],
      note: "Tạo bot với @BotFather, thêm bot vào nhóm/kênh rồi điền chat ID (ví dụ @kenh_cua_ban hoặc -100...).",
    },
    discord: {
      configured: /^https?:\/\//i.test(discordUrl),
      files: ["discord_webhook_url.txt"],
      note: "Lấy URL webhook trong Channel Settings > Integrations > Webhooks. Ảnh gửi kèm dạng embed.",
    },
    mastodon: {
      configured: !!(mastodonInstance && mastodonToken),
      files: ["mastodon_instance.txt", "mastodon_token.txt", "mastodon_max_chars.txt", "mastodon_visibility.txt"],
      note: "Điền tên instance (ví dụ mastodon.social) và access token. Mặc định 500 ký tự, tự chia chuỗi.",
    },
    bluesky: {
      configured: !!(bsky.identifier && bsky.password),
      files: ["bluesky_handle.txt", "bluesky_app_password.txt", "bluesky_pds.txt"],
      note: "Dùng App Password (Settings > App Passwords), không dùng mật khẩu chính. Mặc định 300 ký tự, tự chia chuỗi.",
    },
    webhook: {
      configured: /^https?:\/\//i.test(webhookUrl),
      files: ["webhook_url.txt", "webhook_secret.txt"],
      note: "Gửi JSON (text, parts, ảnh, video) tới n8n/Make/Zapier. Có thể ký HMAC-SHA256 bằng webhook_secret.txt.",
    },
  };

  const out = {};
  for (const key of PLATFORMS) {
    const c = confirmations[key];
    out[key] = {
      configured: c.configured,
      label: LABELS[key] || key,
      files: c.files,
      note: [c.note, needText(NEEDS[key])].filter(Boolean).join(" "),
      need: NEEDS[key],
      limits: limitsFor(key),
    };
  }
  return out;
}

function limitsFor(key) {
  return {
    maxChars: {
      threads: core.MAX_CHARS,
      facebook: 63206,
      instagram: 2200,
      x: x.maxChars(),
      linkedin: 3000,
      pinterest: 800,
      youtube: 5000,
      tiktok: 2200,
      telegram: 4096,
      discord: 2000,
      mastodon: mastodon.maxChars(),
      bluesky: bluesky.TEXT_LIMIT,
      webhook: 0,
    }[key] || 0,
    maxImages: {
      threads: core.MAX_IMAGES,
      facebook: 10,
      instagram: 20,
      x: 4,
      linkedin: 1,
      pinterest: 1,
      youtube: 0,
      tiktok: 0,
      telegram: 10,
      discord: 10,
      mastodon: 4,
      bluesky: 4,
      webhook: 10,
    }[key] || 0,
  };
}

function chunkProblem(label, text, limit) {
  if (!text) return "";
  try {
    chunkText(text, limit, 10);
    return "";
  } catch (e) {
    return `${label}: ${e.message}`;
  }
}

function checkTargets(targets, { video = "", imageCount = 0, text = "" } = {}) {
  /** Trả về danh sách lỗi chặn duyệt cho các nền tảng đã chọn. */
  const errs = [];
  const hasVideo = !!video;
  const hasImage = Number(imageCount) > 0;
  const chars = graphemeLength(text);
  for (const key of targets || []) {
    if (key === "threads") continue; // core.problems đã kiểm tra giới hạn Threads
    if (key === "instagram") {
      if (!hasVideo && !hasImage) errs.push("Instagram cần ít nhất 1 ảnh hoặc video");
      if (chars > 2200) errs.push(`Instagram giới hạn 2200 ký tự, bài đang ${chars}`);
    } else if (key === "pinterest") {
      if (!hasImage) errs.push("Pinterest cần ít nhất 1 ảnh");
    } else if (key === "youtube" || key === "tiktok") {
      // core.targetProblems đã kiểm tra video và file video còn tồn tại
    } else if (key === "linkedin") {
      if (chars > 3000) errs.push(`LinkedIn giới hạn 3000 ký tự, bài đang ${chars}`);
    } else if (key === "facebook") {
      if (chars > 63206) errs.push(`Facebook giới hạn 63206 ký tự, bài đang ${chars}`);
    } else if (key === "x") {
      const p = chunkProblem("X", text, x.maxChars());
      if (p) errs.push(p + " (giới hạn 10 phần)");
    } else if (key === "bluesky") {
      const p = chunkProblem("Bluesky", text, bluesky.TEXT_LIMIT);
      if (p) errs.push(p + " (giới hạn 10 phần)");
    } else if (key === "mastodon") {
      const p = chunkProblem("Mastodon", text, mastodon.maxChars());
      if (p) errs.push(p + " (giới hạn 10 phần)");
    } else if (key === "telegram") {
      const p = chunkProblem("Telegram", text, 4000);
      if (p) errs.push(p + " (giới hạn 10 phần)");
    } else if (key === "discord") {
      const p = chunkProblem("Discord", text, 2000);
      if (p) errs.push(p + " (giới hạn 10 phần)");
    }
  }
  return errs;
}

const PUBLISHERS = {
  facebook: meta.publishFacebook,
  instagram: meta.publishInstagram,
  x: x.publishX,
  linkedin: linkedin.publishLinkedIn,
  pinterest: pinterest.publishPinterest,
  youtube: youtube.publishYoutube,
  tiktok: tiktok.publishTiktok,
  telegram: telegram.publishTelegram,
  discord: discord.publishDiscord,
  mastodon: mastodon.publishMastodon,
  bluesky: bluesky.publishBluesky,
  webhook: webhook.publishWebhook,
};

async function publish(platform, post) {
  const fn = PUBLISHERS[platform];
  if (!fn) throw new core.PostError(`Nền tảng không hỗ trợ: ${platform}`);
  return fn(post);
}

module.exports = { platformStatus, checkTargets, publish, LABELS };
