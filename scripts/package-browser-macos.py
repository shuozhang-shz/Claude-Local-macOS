#!/usr/bin/env python3
# [INPUT]: 固定版本 Browser.app、arm64 CCBrowser 启动器源码与伴生浏览器图标。
# [OUTPUT]: 用临时目录准备并签名浏览器副本，再原子生成 Tauri 资源 Browser.zip。
# [POS]: macOS 打包前置步骤；缺少引擎时调用固定校验值的下载脚本，不读取浏览器用户资料。
# [PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md。
import os
from pathlib import Path
import platform
import plistlib
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / 'browser-runtime'


def run(*args):
    subprocess.run(args, check=True)


def main():
    if platform.system() != 'Darwin':
        raise SystemExit('This packaging command requires macOS.')

    source = RUNTIME / 'Browser.app'
    if not source.exists():
        run(sys.executable, ROOT / 'scripts/fetch-browser.py')

    with tempfile.TemporaryDirectory(prefix='.package-browser-', dir=RUNTIME) as directory:
        stage = Path(directory)
        app = stage / 'Browser.app'
        run('/usr/bin/ditto', '--norsrc', '--noextattr', source, app)
        contents = app / 'Contents'
        info_path = contents / 'Info.plist'
        info = plistlib.loads(info_path.read_bytes())
        if info['CFBundleShortVersionString'] != (RUNTIME / 'version.txt').read_text().strip():
            raise SystemExit('Browser version does not match browser-runtime/version.txt.')

        bin_dir = contents / 'MacOS'
        engine = bin_dir / 'Chromium'
        if not engine.is_file():
            executable = info['CFBundleExecutable']
            if Path(executable).name != executable or executable == 'CCBrowser':
                raise SystemExit('Invalid Chromium executable in Browser.app.')
            (bin_dir / executable).rename(engine)
        run('/usr/bin/lipo', '-verify_arch', 'arm64', engine)

        launcher = bin_dir / 'CCBrowser'
        run('/usr/bin/clang', '-arch', 'arm64', '-O2', RUNTIME / 'launcher/CCBrowser.c', '-o', launcher)
        icon = contents / 'Resources/claude-local-browser.icns'
        run('/usr/bin/ditto', '--norsrc', '--noextattr', RUNTIME / 'icons/app.icns', icon)
        info.update(CFBundleExecutable='CCBrowser', CFBundleIdentifier='ai.local.claude-local.browser',
                    CFBundleName='Claude-Local Browser', CFBundleDisplayName='Claude-Local Browser',
                    CFBundleIconFile=icon.name)
        info_path.write_bytes(plistlib.dumps(info))
        run('/usr/bin/xattr', '-cr', app)
        # Chromium's old signature can refer to the pre-patch Info.plist.
        run('/usr/bin/codesign', '--force', '--sign', '-', '--identifier',
            'org.chromium.Chromium', '--timestamp=none', engine)
        run('/usr/bin/codesign', '--force', '--sign', '-', '--timestamp=none', app)
        run('/usr/bin/codesign', '--verify', '--deep', '--strict', app)

        archive = stage / 'Browser.zip'
        run('/usr/bin/ditto', '-c', '-k', '--keepParent', app, archive)
        os.replace(archive, RUNTIME / 'Browser.zip')


if __name__ == '__main__':
    main()
