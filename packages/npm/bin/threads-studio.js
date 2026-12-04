#!/usr/bin/env node
"use strict";

const { spawn, spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const pkg = require("../package.json");
const pkgRoot = path.resolve(__dirname, "..");
const isWin = process.platform === "win32";

function usage() {
  console.log(`Threads Studio ${pkg.version} (@qphucteam)

Cách dùng:
  npx @qphucteam/threads-studio [tùy chọn]

Tùy chọn:
  --port <số>        Cổng web (mặc định 5050, hoặc biến môi trường PORT)
  --data-dir <path>  Thư mục dữ liệu (mặc định ~/.qphucteam/threads-studio)
  --auth <kênh>      Cấp quyền youtube hoặc tiktok (chạy trước khi đăng video)
  --manual           (TikTok) dán URL callback thủ công khi cấp quyền
  --no-browser       Không tự mở trình duyệt
  --force-install    Cài lại Flask/Pillow vào venv của tool
  -v, --version      In phiên bản
  -h, --help         In trợ giúp

Dữ liệu (data.db, token.txt, imgbb_key.txt, fb_token.txt, youtube_token.json,
tiktok_token.json, kho_anh, kho_video) nằm trong --data-dir.`);
}

function parseArgs(argv) {
  const out = { port: process.env.PORT || "5050", dataDir: "", noBrowser: false, forceInstall: false, auth: "", manual: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "-h" || a === "--help") {
      usage();
      process.exit(0);
    } else if (a === "-v" || a === "--version") {
      console.log(pkg.version);
      process.exit(0);
    } else if (a === "--no-browser") {
      out.noBrowser = true;
    } else if (a === "--manual") {
      out.manual = true;
    } else if (a === "--force-install") {
      out.forceInstall = true;
    } else if (a === "--auth" || a.startsWith("--auth=")) {
      const v = a.includes("=") ? a.slice(a.indexOf("=") + 1) : argv[++i];
      if (!v) throw new Error("Thiếu giá trị cho --auth");
      if (v !== "youtube" && v !== "tiktok") throw new Error("--auth chỉ nhận youtube hoặc tiktok");
      out.auth = v;
    } else if (a === "--port" || a.startsWith("--port=")) {
      const v = a.includes("=") ? a.slice(a.indexOf("=") + 1) : argv[++i];
      if (!v) throw new Error("Thiếu giá trị cho --port");
      out.port = v;
    } else if (a === "--data-dir" || a.startsWith("--data-dir=")) {
      const v = a.includes("=") ? a.slice(a.indexOf("=") + 1) : argv[++i];
      if (!v) throw new Error("Thiếu giá trị cho --data-dir");
      out.dataDir = v;
    } else {
      throw new Error(`Tùy chọn không hợp lệ: ${a}`);
    }
  }
  const port = Number(out.port);
  if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error("--port phải là số từ 1 đến 65535");
  return out;
}

function findAppDir() {
  const bundled = path.join(pkgRoot, "app");
  if (fs.existsSync(path.join(bundled, "app.py"))) return bundled;
  const repo = path.resolve(pkgRoot, "..", "..", "tool");
  if (fs.existsSync(path.join(repo, "app.py"))) return repo;
  throw new Error("Không tìm thấy mã nguồn app. Chạy `npm pack` trong packages/npm hoặc cài lại package.");
}

function findCaption(appDir) {
  const candidates = [
    path.join(appDir, "02_Caption_tuyen_creator.md"),
    path.resolve(appDir, "..", "02_Caption_tuyen_creator.md"),
  ];
  const found = candidates.find((f) => fs.existsSync(f));
  if (!found) throw new Error("Không tìm thấy 02_Caption_tuyen_creator.md.");
  return found;
}

function pythonCandidates() {
  const list = [];
  if (process.env.PYTHON) list.push({ cmd: process.env.PYTHON, args: [] });
  if (isWin) {
    list.push({ cmd: "python", args: [] });
    list.push({ cmd: "py", args: ["-3"] });
  } else {
    list.push({ cmd: "python3", args: [] });
    list.push({ cmd: "python", args: [] });
  }
  return list;
}

function works(py) {
  const r = spawnSync(py.cmd, [...py.args, "-c", "import sys; print(sys.version_info[0])"], {
    stdio: "ignore",
  });
  return r.status === 0;
}

function findPython() {
  for (const py of pythonCandidates()) {
    if (works(py)) return py;
  }
  throw new Error("Không tìm thấy Python 3. Cài Python 3.10+ hoặc đặt biến môi trường PYTHON.");
}

function hasDeps(py) {
  return spawnSync(py.cmd, [...py.args, "-c", "import flask, PIL"], { stdio: "ignore" }).status === 0;
}

function venvPython(dataDir) {
  return isWin
    ? path.join(dataDir, "venv", "Scripts", "python.exe")
    : path.join(dataDir, "venv", "bin", "python");
}

function installDeps(base, dataDir, appDir) {
  const venvDir = path.join(dataDir, "venv");
  const vpy = venvPython(dataDir);
  if (!fs.existsSync(vpy)) {
    console.log("Lần đầu chạy: đang tạo môi trường Python trong " + venvDir + " ...");
    const r = spawnSync(base.cmd, [...base.args, "-m", "venv", venvDir], { stdio: "inherit" });
    if (r.status !== 0) throw new Error("Không tạo được venv. Cài Python 3.10+ kèm module venv.");
  }
  const py = { cmd: vpy, args: [] };
  if (!hasDeps(py)) {
    console.log("Đang cài Flask và Pillow (chỉ lần đầu) ...");
    const r = spawnSync(vpy, ["-m", "pip", "install", "--disable-pip-version-check", "-r",
      path.join(appDir, "requirements.txt")], { stdio: "inherit" });
    if (r.status !== 0) throw new Error("Cài Flask/Pillow thất bại. Kiểm tra mạng rồi chạy lại.");
  }
  return py;
}

function main() {
  const opts = parseArgs(process.argv.slice(2));
  if (opts.manual && opts.auth !== "tiktok") throw new Error("--manual chỉ dùng với --auth tiktok");
  const appDir = findAppDir();
  const dataDir = path.resolve(
    opts.dataDir || process.env.THREADS_STUDIO_DATA_DIR || path.join(os.homedir(), ".qphucteam", "threads-studio")
  );
  fs.mkdirSync(path.join(dataDir, "kho_anh"), { recursive: true });
  fs.mkdirSync(path.join(dataDir, "kho_video"), { recursive: true });

  const base = findPython();
  let py;
  if (!opts.forceInstall && hasDeps(base)) {
    py = base;
  } else {
    py = installDeps(base, dataDir, appDir);
  }

  const port = String(Number(opts.port));
  const env = {
    ...process.env,
    PORT: port,
    THREADS_STUDIO_DATA_DIR: dataDir,
    PYTHONUNBUFFERED: "1",
  };

  if (opts.auth) {
    const script = opts.auth === "youtube" ? "yt_auth.py" : "tiktok_auth.py";
    console.log(`Đang cấp quyền ${opts.auth}. Làm theo hướng dẫn trong cửa sổ này...`);
    const authArgs = [...py.args, path.join(appDir, script)];
    if (opts.manual) authArgs.push("--manual");
    if (opts.noBrowser) authArgs.push("--no-browser");
    const child = spawn(py.cmd, authArgs, { cwd: appDir, env, stdio: "inherit" });
    child.on("error", (e) => {
      console.error("Không chạy được script xác thực:", e.message);
      process.exit(1);
    });
    child.on("close", (code) => process.exit(code == null ? 1 : code));
    return;
  }

  const caption = findCaption(appDir);
  env.THREADS_STUDIO_CAPTION_FILE = caption;
  const args = [...py.args, path.join(appDir, "app.py")];
  if (opts.noBrowser) args.push("--no-browser");

  console.log(`Threads Studio đang chạy tại http://127.0.0.1:${port}`);
  console.log(`Dữ liệu: ${dataDir}`);
  const child = spawn(py.cmd, args, { cwd: appDir, env, stdio: "inherit" });
  child.on("error", (e) => {
    console.error("Không chạy được app:", e.message);
    process.exit(1);
  });
  child.on("close", (code) => process.exit(code == null ? 1 : code));
}

try {
  main();
} catch (e) {
  console.error("Lỗi: " + e.message);
  process.exit(1);
}
