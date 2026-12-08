"use strict";

const fs = require("node:fs");
const path = require("node:path");

const pkgRoot = path.resolve(__dirname, "..");
const repoRoot = path.resolve(pkgRoot, "..", "..");
const src = path.join(repoRoot, "tool");
const dest = path.join(pkgRoot, "app");

const files = [
  "app.py",
  "core.py",
  "generator.py",
  "threads_bot.py",
  "post_scheduled.py",
  "platforms.py",
  "yt_auth.py",
  "tiktok_auth.py",
  "requirements.txt",
  "README.md",
];

if (!fs.existsSync(path.join(src, "app.py"))) {
  console.error("Không tìm thấy tool/app.py để đóng gói.");
  process.exit(1);
}

fs.rmSync(dest, { recursive: true, force: true });
fs.mkdirSync(dest, { recursive: true });
for (const f of files) {
  fs.copyFileSync(path.join(src, f), path.join(dest, f));
}
fs.cpSync(path.join(src, "static"), path.join(dest, "static"), { recursive: true });
fs.copyFileSync(path.join(repoRoot, "02_Caption_tuyen_creator.md"), path.join(dest, "02_Caption_tuyen_creator.md"));

console.log("Đã đóng gói app vào " + dest);
