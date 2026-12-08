"use strict";

/**
 * Cấp quyền / kiểm tra kết nối các nền tảng.
 * Chạy:
 *   node cli.js --auth youtube
 *   node cli.js --auth tiktok [--manual]
 *   node cli.js --auth x|linkedin|pinterest [--manual]
 *   node cli.js --auth instagram|telegram|discord|mastodon|bluesky|webhook
 */

const crypto = require("node:crypto");
const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");
const readline = require("node:readline/promises");
const { stdin, stdout } = require("node:process");
const core = require("./core");
const { openBrowser } = require("./util");
const xPub = require("./publishers/x");
const linkedinPub = require("./publishers/linkedin");
const pinterestPub = require("./publishers/pinterest");
const metaPub = require("./publishers/meta");
const telegramPub = require("./publishers/telegram");
const discordPub = require("./publishers/discord");
const mastodonPub = require("./publishers/mastodon");
const blueskyPub = require("./publishers/bluesky");
const webhookPub = require("./publishers/webhook");

const YT_SCOPE = "https://www.googleapis.com/auth/youtube.upload";
const YT_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth";
const YT_TOKEN_URL = "https://oauth2.googleapis.com/token";
const TT_AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/";
const TT_TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/";
const TT_SCOPE = process.env.TIKTOK_SCOPE || "user.info.basic,video.upload";

function readFirst(name) {
  const file = path.join(core.DATA_DIR, name);
  if (!fs.existsSync(file)) return "";
  for (let line of fs.readFileSync(file, "utf8").replace(/^\uFEFF/, "").split(/\r?\n/)) {
    line = line.trim();
    if (line && !line.startsWith("#")) return line;
  }
  return "";
}

function loadClient(file) {
  if (!fs.existsSync(file)) {
    throw new Error(`Không thấy ${file}. Tải OAuth client JSON của Google về đó trước.`);
  }
  let data;
  try {
    data = JSON.parse(fs.readFileSync(file, "utf8").replace(/^\uFEFF/, ""));
  } catch (e) {
    throw new Error(`${file} không phải JSON hợp lệ: ${e.message}`);
  }
  const block = data.installed || data.web;
  if (!block) throw new Error(`${file} thiếu khối 'installed' hoặc 'web'.`);
  return block;
}

async function exchangeYoutube(code, client, redirectUri) {
  const body = new URLSearchParams({
    code,
    client_id: client.client_id,
    client_secret: client.client_secret,
    redirect_uri: redirectUri,
    grant_type: "authorization_code",
  });
  const res = await fetch(YT_TOKEN_URL, {
    method: "POST",
    body,
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
  const text = await res.text();
  let json;
  try { json = JSON.parse(text); } catch { json = null; }
  if (!res.ok) throw new Error(`Đổi code thất bại (${res.status}): ${text}`);
  return json;
}

/** Mở server localhost, chờ Google/TikTok gọi callback rồi trả code. */
function waitCallback(host, port, pathname, expectedState) {
  return new Promise((resolve, reject) => {
    let done = false;
    const finish = (err, code) => {
      if (done) return;
      done = true;
      server.close();
      if (err) reject(err);
      else resolve(code);
    };
    const server = http.createServer((req, res) => {
      const url = new URL(req.url || "/", `http://${host}:${port}`);
      if (url.pathname !== pathname) {
        res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
        res.end("Not found");
        return;
      }
      const code = url.searchParams.get("code") || "";
      const error = url.searchParams.get("error_description") || url.searchParams.get("error") || "";
      const state = url.searchParams.get("state") || "";
      res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
      res.end(`<html><body style="font-family:sans-serif"><h2>${
        code && !error ? "Đã nhận mã. Quay lại cửa sổ terminal." : "Có lỗi, xem terminal."
      }</h2></body></html>`);
      if (error) return finish(new Error("Bên cấp quyền báo lỗi: " + error));
      if (expectedState && state && state !== expectedState) return finish(new Error("State không khớp, thử lại."));
      if (!code) return finish(new Error("Không nhận được code."));
      finish(null, code);
    });
    server.on("error", (e) => finish(new Error(`Không mở được cổng ${port}: ${e.message}`)));
    server.listen(port, host, () => {
      console.log(`Đang chờ callback tại http://${host}:${port}${pathname} ...`);
    });
  });
}

async function youtubeAuth({ port = 8765, clientSecret = path.join(core.DATA_DIR, "youtube_client_secret.json"), noBrowser = false } = {}) {
  const client = loadClient(clientSecret);
  const redirectUri = `http://127.0.0.1:${port}/oauth2callback`;
  const state = crypto.randomBytes(16).toString("base64url");
  const auth = YT_AUTH_URL + "?" + new URLSearchParams({
    client_id: client.client_id,
    redirect_uri: redirectUri,
    response_type: "code",
    scope: YT_SCOPE,
    access_type: "offline",
    prompt: "consent",
    state,
  });
  console.log("Mở URL này để cấp quyền YouTube upload:");
  console.log(auth);
  if (!noBrowser) openBrowser(auth);
  const pending = waitCallback("127.0.0.1", port, "/oauth2callback", state);
  const code = await pending;
  const token = await exchangeYoutube(code, client, redirectUri);
  const out = {
    client_id: client.client_id,
    client_secret: client.client_secret,
    refresh_token: token.refresh_token || "",
    access_token: token.access_token || "",
    expires_at: Date.now() / 1000 + Number(token.expires_in || 3600),
    scope: token.scope || YT_SCOPE,
    token_type: token.token_type || "Bearer",
  };
  if (!out.refresh_token) console.log("Cảnh báo: Google không trả refresh_token. Xoá quyền app cũ rồi chạy lại.");
  const outFile = path.join(core.DATA_DIR, "youtube_token.json");
  fs.writeFileSync(outFile, JSON.stringify(out, null, 2), "utf8");
  console.log(`Đã lưu ${outFile}`);
}

function parseCode(raw, provider = "Bên cấp quyền") {
  raw = String(raw || "").trim();
  if (raw.startsWith("http")) {
    const q = new URL(raw).searchParams;
    if (q.get("error")) {
      throw new Error(provider + " báo lỗi: " + (q.get("error_description") || q.get("error")));
    }
    return q.get("code") || "";
  }
  return raw;
}

async function exchangeTiktok(code, key, secret, redirectUri) {
  const body = new URLSearchParams({
    client_key: key,
    client_secret: secret,
    code,
    grant_type: "authorization_code",
    redirect_uri: redirectUri,
  });
  const res = await fetch(TT_TOKEN_URL, {
    method: "POST",
    body,
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
  const text = await res.text();
  let json;
  try { json = JSON.parse(text); } catch { json = null; }
  if (!res.ok) throw new Error(`Đổi code thất bại (${res.status}): ${text}`);
  if (!json || !json.access_token) throw new Error("TikTok không trả access_token: " + text);
  return json;
}

async function tiktokAuth({
  port = 8766,
  redirectUri = process.env.TIKTOK_REDIRECT_URI || "",
  manual = false,
  noBrowser = false,
} = {}) {
  const key = process.env.TIKTOK_CLIENT_KEY || readFirst("tiktok_client_key.txt");
  const secret = process.env.TIKTOK_CLIENT_SECRET || readFirst("tiktok_client_secret.txt");
  if (!key || !secret) {
    throw new Error("Thiếu tiktok_client_key.txt / tiktok_client_secret.txt trong thư mục dữ liệu.");
  }
  redirectUri = redirectUri || `http://127.0.0.1:${port}/callback`;
  const state = crypto.randomBytes(16).toString("base64url");
  const auth = TT_AUTH_URL + "?" + new URLSearchParams({
    client_key: key,
    scope: TT_SCOPE,
    response_type: "code",
    redirect_uri: redirectUri,
    state,
  });

  let code = "";
  if (manual) {
    console.log("Mở URL này để cấp quyền TikTok:");
    console.log(auth);
    if (!noBrowser) openBrowser(auth);
    const rl = readline.createInterface({ input: stdin, output: stdout });
    try {
      code = parseCode(await rl.question("Dán URL callback (hoặc mã code): "));
    } finally {
      rl.close();
    }
  } else {
    const parsed = new URL(redirectUri);
    if (!["127.0.0.1", "localhost"].includes(parsed.hostname)) {
      throw new Error("Redirect URI không phải localhost. Đăng ký URI đó trong app TikTok rồi chạy lại với --manual.");
    }
    console.log("Mở URL này để cấp quyền TikTok:");
    console.log(auth);
    if (!noBrowser) openBrowser(auth);
    code = await waitCallback(parsed.hostname, port, parsed.pathname || "/callback", state);
  }
  if (!code) throw new Error("Không nhận được code từ TikTok.");

  const token = await exchangeTiktok(code, key, secret, redirectUri);
  const out = {
    access_token: token.access_token,
    refresh_token: token.refresh_token || "",
    open_id: token.open_id || "",
    scope: token.scope || TT_SCOPE,
    token_type: token.token_type || "Bearer",
    expires_at: Date.now() / 1000 + Number(token.expires_in || 86400),
  };
  const outFile = path.join(core.DATA_DIR, "tiktok_token.json");
  fs.writeFileSync(outFile, JSON.stringify(out, null, 2), "utf8");
  console.log(`Đã lưu ${outFile}`);
}

function saveText(name, value) {
  fs.mkdirSync(core.DATA_DIR, { recursive: true });
  fs.writeFileSync(path.join(core.DATA_DIR, name), String(value).trim() + "\n", "utf8");
}

async function promptText(question) {
  if (!stdin.isTTY) {
    throw new Error("Không có terminal để nhập. Hãy tạo file cấu hình tương ứng trong thư mục dữ liệu.");
  }
  const rl = readline.createInterface({ input: stdin, output: stdout });
  try {
    return (await rl.question(question)).trim();
  } finally {
    rl.close();
  }
}

async function postForm(url, params, headers = {}, provider = "Bên cấp quyền") {
  const res = await fetch(url, {
    method: "POST",
    body: new URLSearchParams(params),
    headers: { "Content-Type": "application/x-www-form-urlencoded", ...headers },
  });
  const text = await res.text();
  let json = null;
  try { json = JSON.parse(text); } catch { json = null; }
  if (!res.ok || !json) {
    throw new Error(`${provider} đổi code thất bại (${res.status}): ${text.slice(0, 300)}`);
  }
  if (json.error) {
    throw new Error(`${provider} báo lỗi: ${json.error_description || json.error}`);
  }
  return json;
}

function basicAuth(clientId, secret) {
  return { Authorization: "Basic " + Buffer.from(`${clientId}:${secret}`).toString("base64") };
}

async function getCode({ authUrl, redirectUri, state, manual, noBrowser, provider }) {
  console.log(`Mở URL này để cấp quyền ${provider}:`);
  console.log(authUrl);
  if (!noBrowser) openBrowser(authUrl);
  if (manual) {
    const raw = await promptText("Dán URL callback (hoặc mã code): ");
    return parseCode(raw, provider);
  }
  const parsed = new URL(redirectUri);
  if (!["127.0.0.1", "localhost"].includes(parsed.hostname)) {
    throw new Error("Redirect URI không phải localhost. Đăng ký URI đó trong app rồi chạy lại với --manual.");
  }
  return waitCallback(parsed.hostname, Number(parsed.port || 80), parsed.pathname || "/callback", state);
}

async function xAuth({ port = 8767, redirectUri = "", manual = false, noBrowser = false } = {}) {
  const { id: clientId, secret } = xPub.client();
  if (!clientId) {
    throw new Error("Thiếu x_client_id.txt (hoặc X_CLIENT_ID). Tạo OAuth 2.0 app trên X Developer Portal trước.");
  }
  const redirect = redirectUri || `http://127.0.0.1:${port}/callback`;
  const verifier = crypto.randomBytes(32).toString("base64url");
  const challenge = crypto.createHash("sha256").update(verifier).digest("base64url");
  const state = crypto.randomBytes(16).toString("base64url");
  const scopes = process.env.X_SCOPES || "tweet.read tweet.write users.read offline.access media.write";
  const authUrl = (process.env.X_AUTH_URL || "https://x.com/i/oauth2/authorize") + "?" + new URLSearchParams({
    response_type: "code",
    client_id: clientId,
    redirect_uri: redirect,
    scope: scopes,
    state,
    code_challenge: challenge,
    code_challenge_method: "S256",
  });
  const code = await getCode({ authUrl, redirectUri: redirect, state, manual, noBrowser, provider: "X" });
  const tokenUrl = process.env.X_TOKEN_URL ||
    ((process.env.X_API_BASE || "https://api.x.com").replace(/\/+$/, "") + "/2/oauth2/token");
  const token = await postForm(tokenUrl, {
    grant_type: "authorization_code",
    code,
    redirect_uri: redirect,
    code_verifier: verifier,
    client_id: clientId,
  }, secret ? basicAuth(clientId, secret) : {}, "X");
  const out = {
    client_id: clientId,
    client_secret: secret || "",
    access_token: token.access_token || "",
    refresh_token: token.refresh_token || "",
    expires_at: Date.now() / 1000 + Number(token.expires_in || 7200),
    scope: token.scope || scopes,
    token_type: token.token_type || "bearer",
    obtained_at: new Date().toISOString(),
  };
  saveText("x_token.json", JSON.stringify(out, null, 2));
  console.log(`Đã lưu ${path.join(core.DATA_DIR, "x_token.json")}`);
  try {
    const me = await xPub.me(out.access_token);
    console.log(`Đã kết nối X: @${me.username || me.id || "?"}`);
  } catch (e) {
    console.warn(`Cảnh báo: chưa kiểm tra được tài khoản X (${e.message}). Token vẫn đã lưu.`);
  }
}

async function linkedinAuth({ port = 8768, redirectUri = "", manual = false, noBrowser = false } = {}) {
  const { id: clientId, secret } = linkedinPub.client();
  if (!clientId || !secret) {
    throw new Error("Thiếu linkedin_client_id.txt / linkedin_client_secret.txt.");
  }
  const redirect = redirectUri || `http://127.0.0.1:${port}/callback`;
  const state = crypto.randomBytes(16).toString("base64url");
  const authUrl = linkedinPub.AUTHORIZE_URL + "?" + new URLSearchParams({
    response_type: "code",
    client_id: clientId,
    redirect_uri: redirect,
    scope: linkedinPub.SCOPES,
    state,
  });
  const code = await getCode({ authUrl, redirectUri: redirect, state, manual, noBrowser, provider: "LinkedIn" });
  const token = await postForm(linkedinPub.TOKEN_URL, {
    grant_type: "authorization_code",
    code,
    redirect_uri: redirect,
    client_id: clientId,
    client_secret: secret,
  }, {}, "LinkedIn");
  const out = {
    client_id: clientId,
    client_secret: secret,
    access_token: token.access_token || "",
    refresh_token: token.refresh_token || "",
    expires_at: Date.now() / 1000 + Number(token.expires_in || 5184000),
    scope: token.scope || linkedinPub.SCOPES,
    token_type: token.token_type || "Bearer",
    obtained_at: new Date().toISOString(),
  };
  if (token.refresh_token_expires_in) {
    out.refresh_token_expires_at = Date.now() / 1000 + Number(token.refresh_token_expires_in);
  }
  saveText("linkedin_token.json", JSON.stringify(out, null, 2));
  console.log(`Đã lưu ${path.join(core.DATA_DIR, "linkedin_token.json")}`);
  try {
    const urn = await linkedinPub.personUrn(out.access_token);
    console.log(`Đã kết nối LinkedIn: ${urn}`);
  } catch (e) {
    console.warn(`Cảnh báo: chưa lấy được hồ sơ LinkedIn (${e.message}). Token vẫn đã lưu.`);
  }
}

async function pickPinterestBoard(access, preset) {
  if (preset) {
    saveText("pinterest_board_id.txt", preset);
    console.log(`Đã lưu board Pinterest: ${preset}`);
    return preset;
  }
  let boards = [];
  try {
    boards = await pinterestPub.listBoards(access);
  } catch (e) {
    throw new Error(`Không lấy được danh sách board Pinterest: ${e.message}. ` +
      "Tạo board trên Pinterest rồi chạy lại, hoặc tạo pinterest_board_id.txt thủ công.");
  }
  if (!boards.length) {
    throw new Error("Tài khoản Pinterest chưa có board nào. Tạo một board rồi chạy lại --auth pinterest.");
  }
  let chosen = null;
  if (boards.length === 1) {
    chosen = boards[0];
  } else {
    console.log("Các board Pinterest:");
    boards.forEach((b, i) => console.log(`  ${i + 1}. ${b.name} (${b.id})`));
    const answer = await promptText("Chọn số thứ tự board muốn đăng: ");
    chosen = boards[Number(answer) - 1] || boards.find((b) => b.id === answer);
  }
  if (!chosen) throw new Error("Không chọn được board Pinterest hợp lệ.");
  saveText("pinterest_board_id.txt", chosen.id);
  console.log(`Đã lưu board Pinterest: ${chosen.name} (${chosen.id})`);
  return chosen.id;
}

async function pinterestAuth({ port = 8769, redirectUri = "", manual = false, noBrowser = false, boardId = "" } = {}) {
  const { id: clientId, secret } = pinterestPub.client();
  if (!clientId || !secret) {
    throw new Error("Thiếu pinterest_client_id.txt / pinterest_client_secret.txt.");
  }
  const redirect = redirectUri || `http://127.0.0.1:${port}/callback`;
  const state = crypto.randomBytes(16).toString("base64url");
  const authUrl = pinterestPub.AUTHORIZE_URL + "?" + new URLSearchParams({
    response_type: "code",
    client_id: clientId,
    redirect_uri: redirect,
    scope: pinterestPub.SCOPES,
    state,
  });
  const code = await getCode({ authUrl, redirectUri: redirect, state, manual, noBrowser, provider: "Pinterest" });
  const token = await postForm(pinterestPub.TOKEN_URL, {
    grant_type: "authorization_code",
    code,
    redirect_uri: redirect,
    continuous_refresh: "true",
  }, basicAuth(clientId, secret), "Pinterest");
  const out = {
    client_id: clientId,
    client_secret: secret,
    access_token: token.access_token || "",
    refresh_token: token.refresh_token || "",
    expires_at: Date.now() / 1000 + Number(token.expires_in || 2592000),
    scope: token.scope || pinterestPub.SCOPES,
    token_type: token.token_type || "Bearer",
    obtained_at: new Date().toISOString(),
  };
  if (token.refresh_token_expires_in) {
    out.refresh_token_expires_at = Date.now() / 1000 + Number(token.refresh_token_expires_in);
  }
  saveText("pinterest_token.json", JSON.stringify(out, null, 2));
  console.log(`Đã lưu ${path.join(core.DATA_DIR, "pinterest_token.json")}`);
  await pickPinterestBoard(out.access_token, boardId);
}

async function instagramAuth() {
  const token = metaPub.igToken();
  if (!token) {
    throw new Error("Chưa có ig_token.txt hoặc fb_token.txt. Tạo token Meta có quyền instagram_content_publish trước.");
  }
  let igId = metaPub.igUserId();
  if (!igId) {
    if (metaPub.fbPageId()) {
      igId = await metaPub.discoverIgUserId(token);
    } else {
      const me = await metaPub.graphCall("GET", "me", { fields: "id,username" }, token, "Instagram");
      if (me.id) {
        igId = String(me.id);
        saveText("ig_user_id.txt", igId);
      }
    }
  }
  if (!igId) throw new Error("Không tìm được IG user id. Điền ig_user_id.txt thủ công.");
  const info = await metaPub.graphCall("GET", igId, { fields: "id,username" }, token, "Instagram");
  console.log(`Đã kết nối Instagram: @${info.username || info.id} (${igId})`);
}

async function telegramAuth({ chatId = "" } = {}) {
  let token = telegramPub.botToken();
  let chat = chatId || telegramPub.chatId();
  if (!token) {
    token = await promptText("Nhập bot token của Telegram (từ @BotFather): ");
    if (token) saveText("telegram_bot_token.txt", token);
  }
  if (!token) throw new Error("Thiếu telegram_bot_token.txt.");
  if (chatId) saveText("telegram_chat_id.txt", chatId);
  const me = await telegramPub.tgApi("getMe", {}, token);
  console.log(`Bot Telegram: @${me.username || me.first_name || me.id}`);

  if (!chat) {
    let updates = [];
    try {
      updates = await telegramPub.tgApi("getUpdates", {}, token);
    } catch (e) {
      console.warn(`Không lấy được danh sách chat: ${e.message}`);
    }
    const chats = [];
    for (const u of updates || []) {
      const c = (u.message || u.edited_message || u.channel_post || u.my_chat_member || {}).chat;
      if (c && c.id && !chats.some((x) => String(x.id) === String(c.id))) {
        chats.push({ id: String(c.id), name: c.title || c.username || c.first_name || "?" });
      }
    }
    if (chats.length) {
      console.log("Các chat gần đây:");
      chats.slice(0, 10).forEach((c) => console.log(`  ${c.name}: ${c.id}`));
    } else {
      console.log("Chưa thấy chat nào. Nhắn thử vào nhóm/kênh của bot rồi chạy lại.");
    }
    chat = await promptText("Nhập chat ID (hoặc @username kênh công khai): ");
    if (!chat) throw new Error("Chưa có chat ID để kiểm tra.");
    saveText("telegram_chat_id.txt", chat);
  }
  const { chat: info } = await telegramPub.verify(token, chat);
  console.log(`Đã kết nối Telegram: ${info.title || info.username || chat} (${chat})`);
}

async function discordAuth() {
  let url = discordPub.webhookUrl();
  if (!url) {
    url = await promptText("Nhập Discord webhook URL: ");
    if (!url) throw new Error("Thiếu discord_webhook_url.txt.");
    saveText("discord_webhook_url.txt", url);
  }
  if (!/^https?:\/\//i.test(url)) throw new Error("Discord webhook URL phải bắt đầu bằng http(s).");
  const info = await discordPub.webhookInfo();
  console.log(`Đã kết nối Discord webhook: ${info.name || "webhook"} ` +
    `(channel ${info.channel_id || "?"}, guild ${info.guild_id || "?"})`);
}

async function mastodonAuth() {
  let instance = mastodonPub.instance();
  let token = mastodonPub.token();
  if (!instance) {
    instance = await promptText("Nhập tên instance Mastodon (ví dụ mastodon.social): ");
    if (instance) saveText("mastodon_instance.txt", instance);
  }
  if (!token) {
    token = await promptText("Nhập access token Mastodon: ");
    if (token) saveText("mastodon_token.txt", token);
  }
  if (!instance || !token) throw new Error("Thiếu mastodon_instance.txt hoặc mastodon_token.txt.");
  const acct = await mastodonPub.verify();
  console.log(`Đã kết nối Mastodon: @${acct.username || acct.acct || "?"} (${acct.url || instance})`);
  try {
    const info = await mastodonPub.instanceInfo();
    const max = info.configuration && info.configuration.statuses && info.configuration.statuses.max_characters;
    if (max && !fs.existsSync(path.join(core.DATA_DIR, "mastodon_max_chars.txt"))) {
      saveText("mastodon_max_chars.txt", max);
      console.log(`Đã lưu giới hạn ký tự của instance: ${max}`);
    }
  } catch (e) {
    console.warn(`Không đọc được cấu hình instance: ${e.message}`);
  }
}

async function blueskyAuth() {
  const creds = blueskyPub.credentials();
  let handle = creds.identifier;
  let password = creds.password;
  if (!handle) {
    handle = await promptText("Nhập handle Bluesky (ví dụ ten.bsky.social): ");
    if (handle) saveText("bluesky_handle.txt", handle.replace(/^@/, ""));
  }
  if (!password) {
    password = await promptText("Nhập App Password Bluesky: ");
    if (password) saveText("bluesky_app_password.txt", password);
  }
  if (!handle || !password) throw new Error("Thiếu bluesky_handle.txt hoặc bluesky_app_password.txt.");
  const session = await blueskyPub.createSession();
  console.log(`Đã kết nối Bluesky: @${session.handle || handle} (${session.did})`);
}

async function webhookAuth() {
  let url = webhookPub.webhookUrl();
  if (!url) {
    url = await promptText("Nhập webhook URL (n8n/Make/Zapier...): ");
    if (!url) throw new Error("Thiếu webhook_url.txt.");
    saveText("webhook_url.txt", url);
  }
  try {
    new URL(url);
  } catch {
    throw new Error("Webhook URL không hợp lệ.");
  }
  if (!/^https?:\/\//i.test(url)) throw new Error("Webhook URL phải bắt đầu bằng http(s).");
  console.log("Webhook đã cấu hình: " + url);
  console.log("Payload sẽ gửi: event, post_id, text, parts, images, video, created_at.");
}

module.exports = {
  youtubeAuth, tiktokAuth,
  xAuth, linkedinAuth, pinterestAuth, instagramAuth,
  telegramAuth, discordAuth, mastodonAuth, blueskyAuth, webhookAuth,
};

