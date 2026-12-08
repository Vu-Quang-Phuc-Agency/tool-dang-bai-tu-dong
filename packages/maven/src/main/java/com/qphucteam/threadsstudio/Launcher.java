package com.qphucteam.threadsstudio;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Enumeration;
import java.util.List;
import java.util.Locale;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import java.util.stream.Stream;

/**
 * Launcher cho Threads Studio: giải nén app Python đi kèm trong jar, chuẩn bị venv
 * (Flask + Pillow) và chạy web app tại http://127.0.0.1:PORT.
 */
public final class Launcher {
    private static final String VERSION = "1.0.0";
    private static final String APP_PREFIX = "app/";
    private static final boolean WINDOWS =
            System.getProperty("os.name", "").toLowerCase(Locale.ROOT).contains("win");

    private Launcher() {
    }

    public static void main(String[] args) {
        try {
            run(args);
        } catch (Exception e) {
            System.err.println("Lỗi: " + e.getMessage());
            System.exit(1);
        }
    }

    private static void run(String[] args) throws Exception {
        String portValue = System.getenv().getOrDefault("PORT", "5050");
        Path dataDirOverride = null;
        boolean noBrowser = false;
        boolean forceInstall = false;
        String auth = "";

        for (int i = 0; i < args.length; i++) {
            String a = args[i];
            switch (a) {
                case "-h", "--help" -> {
                    usage();
                    return;
                }
                case "-v", "--version" -> {
                    System.out.println(VERSION);
                    return;
                }
                case "--no-browser" -> noBrowser = true;
                case "--force-install" -> forceInstall = true;
                case "--auth" -> auth = requireValue(args, ++i, "--auth");
                case "--port" -> portValue = requireValue(args, ++i, "--port");
                case "--data-dir" -> dataDirOverride = Paths.get(requireValue(args, ++i, "--data-dir"));
                default -> {
                    if (a.startsWith("--port=")) {
                        portValue = a.substring("--port=".length());
                    } else if (a.startsWith("--data-dir=")) {
                        dataDirOverride = Paths.get(a.substring("--data-dir=".length()));
                    } else if (a.startsWith("--auth=")) {
                        auth = a.substring("--auth=".length());
                    } else {
                        throw new IllegalArgumentException("Tùy chọn không hợp lệ: " + a);
                    }
                }
            }
        }

        int port = parsePort(portValue);

        Path root = Paths.get(System.getenv().getOrDefault("THREADS_STUDIO_HOME",
                Paths.get(System.getProperty("user.home"), ".qphucteam", "threads-studio").toString()));
        Path dataDir = dataDirOverride != null
                ? dataDirOverride
                : Paths.get(System.getenv().getOrDefault("THREADS_STUDIO_DATA_DIR", root.resolve("data").toString()));
        Path appDir = root.resolve("app");
        dataDir = dataDir.toAbsolutePath().normalize();
        appDir = appDir.toAbsolutePath().normalize();

        if (!auth.isEmpty() && !auth.equals("youtube") && !auth.equals("tiktok")) {
            throw new IllegalArgumentException("--auth chỉ nhận youtube hoặc tiktok");
        }

        extractApp(appDir);
        Files.createDirectories(dataDir.resolve("kho_anh"));
        Files.createDirectories(dataDir.resolve("kho_video"));

        String basePython = findPython();
        String python = ensurePython(basePython, dataDir, appDir, forceInstall);

        if (!auth.isEmpty()) {
            Path script = appDir.resolve(auth.equals("youtube") ? "yt_auth.py" : "tiktok_auth.py");
            System.out.println("Đang cấp quyền " + auth + ". Làm theo hướng dẫn trong cửa sổ này...");
            ProcessBuilder pb = new ProcessBuilder(python, script.toString()).inheritIO();
            pb.environment().put("THREADS_STUDIO_DATA_DIR", dataDir.toString());
            pb.environment().put("PYTHONUNBUFFERED", "1");
            System.exit(pb.start().waitFor());
        }

        Path caption = appDir.resolve("02_Caption_tuyen_creator.md");
        if (!Files.isRegularFile(caption)) {
            throw new IllegalStateException("Thiếu 02_Caption_tuyen_creator.md trong " + appDir);
        }

        List<String> command = new ArrayList<>();
        command.add(python);
        command.add(appDir.resolve("app.py").toString());
        if (noBrowser) {
            command.add("--no-browser");
        }

        ProcessBuilder pb = new ProcessBuilder(command).inheritIO();
        pb.environment().put("PORT", Integer.toString(port));
        pb.environment().put("THREADS_STUDIO_DATA_DIR", dataDir.toString());
        pb.environment().put("THREADS_STUDIO_CAPTION_FILE", caption.toString());
        pb.environment().put("PYTHONUNBUFFERED", "1");

        System.out.println("Threads Studio " + VERSION + " đang chạy tại http://127.0.0.1:" + port);
        System.out.println("Dữ liệu: " + dataDir);
        Process child = pb.start();
        System.exit(child.waitFor());
    }

    private static String requireValue(String[] args, int index, String flag) {
        if (index >= args.length) {
            throw new IllegalArgumentException("Thiếu giá trị cho " + flag);
        }
        return args[index];
    }

    private static int parsePort(String value) {
        try {
            int port = Integer.parseInt(value);
            if (port < 1 || port > 65535) {
                throw new NumberFormatException();
            }
            return port;
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("--port phải là số từ 1 đến 65535");
        }
    }

    private static void usage() {
        System.out.println("""
                Threads Studio %s (com.qphucteam:threads-studio)

                Cách dùng:
                  java -jar threads-studio.jar [tùy chọn]

                Tùy chọn:
                  --port <số>        Cổng web (mặc định 5050, hoặc biến môi trường PORT)
                  --data-dir <path>  Thư mục dữ liệu (mặc định ~/.qphucteam/threads-studio/data)
                  --auth <kênh>      Cấp quyền youtube hoặc tiktok
                  --no-browser       Không tự mở trình duyệt
                  --force-install    Cài lại Flask/Pillow vào venv
                  -v, --version      In phiên bản
                  -h, --help         In trợ giúp
                """.formatted(VERSION));
    }

    private static void extractApp(Path appDir) throws Exception {
        Path self = Paths.get(Launcher.class.getProtectionDomain().getCodeSource().getLocation().toURI());
        Files.createDirectories(appDir);

        if (Files.isDirectory(self)) {
            Path source = self.resolve("app");
            if (!Files.isDirectory(source)) {
                throw new IllegalStateException("Không thấy tài nguyên app/ trong " + self);
            }
            copyTree(source, appDir);
            return;
        }

        try (JarFile jar = new JarFile(self.toFile())) {
            Enumeration<JarEntry> entries = jar.entries();
            while (entries.hasMoreElements()) {
                JarEntry entry = entries.nextElement();
                String name = entry.getName();
                if (!name.startsWith(APP_PREFIX) || entry.isDirectory()) {
                    continue;
                }
                Path target = appDir.resolve(name.substring(APP_PREFIX.length()));
                Files.createDirectories(target.getParent());
                try (InputStream in = jar.getInputStream(entry)) {
                    Files.copy(in, target, StandardCopyOption.REPLACE_EXISTING);
                }
            }
        }
    }

    private static void copyTree(Path source, Path target) throws Exception {
        try (Stream<Path> walk = Files.walk(source)) {
            for (Path path : (Iterable<Path>) walk::iterator) {
                Path dest = target.resolve(source.relativize(path).toString());
                if (Files.isDirectory(path)) {
                    Files.createDirectories(dest);
                } else {
                    Files.createDirectories(dest.getParent());
                    Files.copy(path, dest, StandardCopyOption.REPLACE_EXISTING);
                }
            }
        }
    }

    private static String findPython() {
        List<String> candidates = new ArrayList<>();
        String configured = System.getenv("PYTHON");
        if (configured != null && !configured.isBlank()) {
            candidates.add(configured);
        }
        candidates.add("python3");
        candidates.add("python");
        if (WINDOWS) {
            candidates.add("py");
        }
        for (String candidate : candidates) {
            if (canRun(candidate)) {
                return candidate;
            }
        }
        throw new IllegalStateException("Không tìm thấy Python 3. Cài Python 3.10+ hoặc đặt biến môi trường PYTHON.");
    }

    private static boolean canRun(String python) {
        try {
            Process p = new ProcessBuilder(python, "-c", "import sys; print(sys.version_info[0])")
                    .redirectErrorStream(true)
                    .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                    .start();
            return p.waitFor() == 0;
        } catch (Exception e) {
            return false;
        }
    }

    private static boolean hasDeps(String python) {
        try {
            Process p = new ProcessBuilder(python, "-c", "import flask, PIL")
                    .redirectErrorStream(true)
                    .redirectOutput(ProcessBuilder.Redirect.DISCARD)
                    .start();
            return p.waitFor() == 0;
        } catch (Exception e) {
            return false;
        }
    }

    private static String ensurePython(String basePython, Path dataDir, Path appDir, boolean force)
            throws Exception {
        if (!force && hasDeps(basePython)) {
            return basePython;
        }
        Path venvDir = dataDir.resolve("venv");
        Path venvPython = WINDOWS
                ? venvDir.resolve("Scripts").resolve("python.exe")
                : venvDir.resolve("bin").resolve("python");

        if (!Files.exists(venvPython)) {
            System.out.println("Lần đầu chạy: đang tạo môi trường Python trong " + venvDir + " ...");
            int code = new ProcessBuilder(basePython, "-m", "venv", venvDir.toString())
                    .inheritIO().start().waitFor();
            if (code != 0) {
                throw new IllegalStateException("Không tạo được venv. Cài Python 3.10+ kèm module venv.");
            }
        }

        String python = venvPython.toString();
        if (force || !hasDeps(python)) {
            System.out.println("Đang cài Flask và Pillow (chỉ lần đầu) ...");
            int code = new ProcessBuilder(python, "-m", "pip", "install",
                    "--disable-pip-version-check", "-r", appDir.resolve("requirements.txt").toString())
                    .inheritIO().start().waitFor();
            if (code != 0) {
                throw new IllegalStateException("Cài Flask/Pillow thất bại. Kiểm tra mạng rồi chạy lại.");
            }
        }
        return python;
    }
}
