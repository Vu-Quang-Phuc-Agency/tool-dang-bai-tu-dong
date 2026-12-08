"use strict";

/**
 * Lịch tự đăng, port từ tool/post_scheduled.py.
 *
 * Chạy một lần (dùng cho cron/Task Scheduler, giống bản Python):
 *   node lib/scheduler.js
 *
 * Chạy liên tục, tự kiểm tra mỗi 12 phút:
 *   node lib/scheduler.js --loop
 *
 * Tùy chọn:
 *   --data-dir <path>   thư mục dữ liệu
 *   --interval <phút>   khoảng cách giữa các lượt khi dùng --loop (mặc định 12)
 *
 * Với từng tài khoản đang bật, theo thứ tự:
 * 0. Tài khoản đang tạm nghỉ hoặc ngoài giờ vàng thì bỏ qua.
 * 1. Còn bài đã duyệt của tài khoản đó thì đăng bài đó trước.
 * 2. Hàng chờ trống mà tài khoản đang bật Tự động đăng thì tự tạo bài mới và đăng.
 * Mỗi tài khoản đăng tối đa 1 bài mỗi lượt, theo giới hạn riêng.
 * Cứ khoảng 3 giờ tự cập nhật số liệu các bài 3 ngày gần nhất.
 */

const fs = require("node:fs");
const path = require("node:path");

function parseArgs(argv) {
  const out = { dataDir: "", loop: false, interval: 12 };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    const value = () => {
      const v = a.includes("=") ? a.slice(a.indexOf("=") + 1) : argv[++i];
      if (!v) throw new Error(`Thiếu giá trị cho ${a.split("=")[0]}`);
      return v;
    };
    if (a === "--loop") out.loop = true;
    else if (a === "--data-dir" || a.startsWith("--data-dir=")) out.dataDir = value();
    else if (a === "--interval" || a.startsWith("--interval=")) out.interval = Number(value());
    else if (a === "-h" || a === "--help") {
      console.log("node lib/scheduler.js [--loop] [--interval <phút>] [--data-dir <path>]");
      process.exit(0);
    } else {
      throw new Error(`Tùy chọn không hợp lệ: ${a}`);
    }
  }
  if (!Number.isFinite(out.interval) || out.interval < 1) throw new Error("--interval phải là số phút từ 1 trở lên");
  return out;
}

const opts = parseArgs(process.argv.slice(2));
if (opts.dataDir) process.env.THREADS_STUDIO_DATA_DIR = path.resolve(opts.dataDir);

const core = require("./core");
const { sleep } = require("./util");

const METRICS_EVERY_HOURS = 3;
const LOG_FILE = path.join(core.DATA_DIR, "run_log.txt");

function log(msg) {
  const line = String(msg);
  try {
    fs.appendFileSync(LOG_FILE, line + "\n", "utf8");
  } catch {
    // không ghi được log vẫn phải chạy tiếp
  }
  console.log(line);
}

async function refreshMetricsIfDue() {
  const con = core.db();
  const row = con.get("SELECT value FROM settings WHERE key='metrics_refreshed_at'");
  if (row && Date.now() - Date.parse(row.value) < METRICS_EVERY_HOURS * 3600 * 1000) return;
  con.run("INSERT OR REPLACE INTO settings (key, value) VALUES ('metrics_refreshed_at', ?)", [core.now()]);
  try {
    const n = await core.refreshMetrics(null, 3);
    log(`Đã cập nhật số liệu ${n} bài trong 3 ngày gần nhất.`);
  } catch (e) {
    log(`[SỐ LIỆU] Chưa cập nhật được: ${e.message}`);
  }
}

async function runOnce() {
  log(`\n----- ${core.now()} -----`);
  let accounts = [];
  try {
    core.migrateOldLog();
    accounts = core.listAccounts().filter((a) => a.enabled);
  } catch (e) {
    log(`[LỖI KHÁC] ${e.name}: ${e.message}`);
    accounts = [];
  }
  if (!accounts.length) log("Chưa có tài khoản nào đang bật. Thêm hoặc bật tài khoản ở tab Tài khoản.");
  let postedBefore = false;
  for (const acc of accounts) {
    const who = `@${acc.username || acc.id}`;
    try {
      if (core.isPaused(acc)) {
        log(`${who}: đang tạm nghỉ tới hết ngày ${acc.paused_until}, bỏ qua.`);
        continue;
      }
      if (!core.inPostWindow(acc)) {
        log(`${who}: ngoài giờ đăng (${acc.post_windows}), bỏ qua.`);
        continue;
      }
      if (postedBefore) await sleep(45000); // các tài khoản không đăng cùng một lúc
      let r = await core.postNextApproved(acc.id);
      if (r === null) {
        if (acc.auto_mode) {
          r = await core.autoPost(acc.id);
          log(`${who} [TỰ ĐỘNG] đã tạo và đăng bài ${r[0]}: ${r[1] || "(chưa lấy được link)"}`);
        } else {
          log(`${who}: hàng chờ trống và đang tắt Tự động đăng, bỏ qua.`);
          continue;
        }
      } else {
        log(`${who} [ĐÃ ĐĂNG] bài đã duyệt ${r[0]}: ${r[1] || "(chưa lấy được link)"}`);
      }
      postedBefore = true;
    } catch (e) {
      log(`${who} [BỎ QUA/LỖI] ${e.message}`);
    }
  }
  try {
    await refreshMetricsIfDue();
  } catch (e) {
    log(`[SỐ LIỆU] [LỖI KHÁC] ${e.name}: ${e.message}`);
  }
}

async function main() {
  if (!opts.loop) {
    await runOnce();
    return;
  }
  let running = false;
  const tick = async () => {
    if (running) return;
    running = true;
    try {
      await runOnce();
    } catch (e) {
      log(`[LỖI KHÁC] ${e.name}: ${e.message}`);
    } finally {
      running = false;
    }
  };
  await tick();
  setInterval(tick, opts.interval * 60 * 1000);
  console.log(`Lịch tự đăng đang chạy, kiểm tra mỗi ${opts.interval} phút. Giữ cửa sổ này mở.`);
}

main().catch((e) => {
  console.error("Lỗi: " + e.message);
  process.exit(1);
});
