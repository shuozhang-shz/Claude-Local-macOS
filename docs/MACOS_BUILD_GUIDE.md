# Claude-Local 0.4.5 for macOS

此版本基于 [yq04/Claude-Local](https://github.com/yq04/Claude-Local) 0.4.5，构建目标为 Apple Silicon（arm64）。保留根目录的 `LICENSE`、`NOTICE.md` 及浏览器原有署名资源。

## 构建

在 Apple Silicon Mac 上安装 Xcode Command Line Tools、Rust、Bun 和 Python 3.11 或更高版本。首次打包需要联网以下载锁定版本的依赖和经 SHA-256 校验的 Fingerprint Chromium。也可在第一次构建前运行 `python3 scripts/fetch-browser.py`，单独准备引擎。

```sh
bun install --frozen-lockfile
bun run build:macos
```

构建产物在 `src-tauri/target/aarch64-apple-darwin/release/bundle/`。正常构建会生成带 Finder 安装布局的 DMG，需要允许打包程序挂载临时磁盘映像。也可以从已有的签名应用生成带相同背景和图标位置的 DMG：

```sh
bun run build:macos --bundles app
mkdir -p releases
bash scripts/create-macos-dmg.sh \
  src-tauri/target/aarch64-apple-darwin/release/bundle/macos/Claude-Local.app \
  releases/Claude-Local_0.4.5_aarch64_Setup.dmg
```

## 功能范围

Mac 版沿用 0.4.5 主程序界面及原生运行时，使用原生窗口按钮和本机伴生浏览器。新版自动接力终端及子代理包装脚本仍依赖 Windows，Mac 版会在尝试安装或启动这些工具时给出提示。独立的 Claude Code `statusLine` 脚本仍沿用 Windows 目录约定。在线额度采集需要应用可找到的 Python 3.10 或更高版本及 `cryptography`。

打开 DMG 后，将 Claude-Local 拖入 Applications 安装。安装包采用临时签名，未进行 Apple 公证。
