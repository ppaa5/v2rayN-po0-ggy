"""Build from the pinned bootstrap revision, then track stable upstream releases."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import zipfile

env = os.environ
BASE = "565b03df92254412a9365bee3c4d6cc8fbd334c6"
CORES = "8f49772a9dd37b3e1c9d7806988c491eaf466d3b"
REPO = "ppaa5/v2rayN-po0-ggy"
PLATFORMS = {"windows": "win", "linux": "linux", "macos": "osx"}
DIST = Path("dist")
UP = Path("upstream")
SRC = UP / "v2rayN"


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def api(path):
    return json.loads(sp.check_output(["gh", "api", "repos/" + path]))


def plan():
    releases = api(REPO + "/releases?per_page=50")
    latest = next((r for r in releases if not r["draft"] and not r["prerelease"]), None)
    version, sha = "8.0.7", BASE
    if latest:
        prior = re.search(r"Upstream: (\d+\.\d+\.\d+) ([0-9a-f]{40})", latest["body"])
        check(prior, "Missing provenance in latest release")
        upstream = api("2dust/v2rayN/releases/latest")
        ref = upstream["tag_name"]
        check(re.fullmatch(r"v?\d+\.\d+\.\d+", ref), "Unrecognized upstream stable tag")
        version = ref.lstrip("v")
        if tuple(map(int, version.split("."))) <= tuple(map(int, prior[1].split("."))):
            if env["GITHUB_EVENT_NAME"] == "schedule":
                print("No new stable release")
                return
            version, sha = prior.groups()
        else:
            sha = api("2dust/v2rayN/commits/" + ref)["sha"]
    check(re.fullmatch("[0-9a-f]{40}", sha), "Invalid upstream SHA")
    tag = "v1.0." + str(int(env["GITHUB_RUN_NUMBER"]))
    if latest:
        check(int(tag.split(".")[-1]) > int(latest["tag_name"].split(".")[-1]), "Stale run")
    print(f"{tag}: {version} {sha}")
    with open(env["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        print(f"version={version}\nsha={sha}\ntag={tag}", file=out)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def prepare():
    check(sp.check_output(["git", "rev-parse", "HEAD"], cwd=UP).decode().strip() == env["UPSTREAM_SHA"], "Unexpected source")
    patch = Path("channel.patch").resolve()
    for options in [["--check"], []]:
        sp.run(["git", "apply", *options, str(patch)], cwd=UP, check=True)
    src = SRC / "ServiceLib/Services/ChannelUpdate.cs"
    original = src.read_text(encoding="utf-8")
    check(original.count('"1.0.0"') == 1, "Version marker missing")
    src.write_text(original.replace('"1.0.0"', '"' + env["CHANNEL_TAG"][1:] + '"'), encoding="utf-8")
    check(f'<Version>{env["UPSTREAM_VERSION"]}</Version>' in (SRC / "Directory.Build.props").read_text(encoding="utf-8"), "Upstream version mismatch")
    for source, marker in [
        ("ServiceLib/Global.cs", "ECoreType.v2rayN, ChannelUpdate.Repository"),
        ("ServiceLib/Services/UpdateService.cs", "ChannelUpdate.Verify("),
        ("ServiceLib/Manager/AppManager.cs", "WhitelistService.Instance"),
        ("v2rayN.Windows/Views/MainWindow.xaml.cs", "InitializeWhitelistHeader()"),
        ("v2rayN.Desktop/Views/MainWindow.axaml.cs", "InitializeWhitelistHeader()"),
    ]:
        check(marker in (SRC / source).read_text(encoding="utf-8"), source + " lost integration")
    sp.run(["dotnet", "build", "ServiceLib.Tests"], cwd=SRC, check=True)
    sp.run(["dotnet", "test", "--project", "./ServiceLib.Tests", "--no-build", "--",
            "--minimum-expected-tests", "48", "--treenode-filter",
            "/*/*/(WhitelistTests|CoreConfigV2rayTunTests|CoreConfigSingboxTunTests)/*"], cwd=SRC, check=True)


def package(platform, arch):
    rid = PLATFORMS[platform] + "-" + arch
    name = "v2rayN-" + platform + "-" + ("64" if arch == "x64" else arch)
    bundle = Path(name)
    core = Path(name + ".zip")
    hashes = {line.split()[1]: line.split()[0] for line in Path("core.sha256").read_text().splitlines()}
    sp.run(["curl.exe", "-fsSL", "--retry", "4", "-o", str(core),
            f"https://raw.githubusercontent.com/2dust/v2rayN-core-bin/{CORES}/{core.name}"], check=True)
    check(digest(core) == hashes[core.name], "Core checksum failed")
    with zipfile.ZipFile(core) as z:
        z.extractall()
    check((bundle / "bin").is_dir(), "Unexpected core layout")
    root = bundle
    if platform == "macos":
        app = bundle / "v2rayN.app/Contents"
        root = app / "MacOS"
        root.mkdir(parents=True)
        shutil.move(str(bundle / "bin"), root / "bin")
        (app / "Resources").mkdir()
        plist = (UP / "scripts/package-osx.sh").read_text(encoding="utf-8")
        plist = plist[plist.index("<?xml"):plist.index("</plist>")+8]
        (app / "Info.plist").write_text(plist.replace("$" + "{Version}", env["UPSTREAM_VERSION"]), encoding="utf-8")
        (root / "NotStoreConfigHere.txt").write_text("Use application data")
    gui = "v2rayN.Windows" if platform == "windows" else "v2rayN.Desktop"
    for project in ["AmazTool", gui]:
        sp.run(["dotnet", "publish", project, "-c", "Release", "-r", rid,
                "--self-contained", "true", "-p:IsAot=false", "-o", str(root.resolve())], cwd=SRC, check=True)
    if platform == "macos":
        shutil.copy(root / "v2rayN.icns", app / "Resources/AppIcon.icns")
    for doc in ["LICENSE", "PO0-GGY.md"]:
        shutil.copy(UP / doc, bundle / doc)
    (root / "channel.txt").write_text(env["CHANNEL_TAG"] + " " + env["UPSTREAM_SHA"])
    with zipfile.ZipFile(DIST / core.name, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as out:
        for f in sorted(bundle.rglob("*")):
            if not f.is_file() or f.suffix in (".pdb", ".debug", ".dbg", ".sym"):
                continue
            item = zipfile.ZipInfo.from_file(f, f.as_posix())
            item.create_system = 3
            mode = 0o100755 if f.name in {"v2rayN","AmazTool","xray","mihomo","sing-box"} else 0o100644
            item.external_attr = mode << 16
            out.writestr(item, f.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=1)


def publish():
    tag, version, sha = env["CHANNEL_TAG"], env["UPSTREAM_VERSION"], env["UPSTREAM_SHA"]
    check(re.fullmatch(r"v1\.0\.[1-9]\d*", tag), "Bad tag")
    names = {f"v2rayN-{plat}-{arch}.zip" for plat in PLATFORMS for arch in ("64", "arm64")}
    check({p.name for p in DIST.iterdir()} == names, "Expected six packages")
    sums = []
    for path in sorted(DIST.iterdir()):
        prefix = path.stem + "/"
        mac = "-macos-" in prefix
        root = prefix + ("v2rayN.app/Contents/MacOS/" if mac else "")
        suffix = ".exe" if "-windows-" in prefix else ""
        with zipfile.ZipFile(path) as z:
            check(z.testzip() is None, "CRC failed")
            files = z.namelist()
            check(len(set(s.casefold() for s in files)) == len(files), "Duplicate names")
            for s in files:
                check(s.startswith(prefix) and not re.search(r"\\|:|\.\.|guiConfigs|po0-ggy\.(private|cache)|\.pdb$", s, re.I), s)
            for binary in ["v2rayN", "AmazTool", "xray", "mihomo", "sing-box"]:
                found = [s for s in files if s.startswith(root) and s.endswith("/" + binary + suffix)]
                check(len(found) == 1 and (suffix or (z.getinfo(found[0]).external_attr >> 16) & 0o100), binary)
            check(z.read(root + "channel.txt").decode() == tag + " " + sha, "Wrong build")
            check(root + "v2rayN" + suffix in files and root + "AmazTool" + suffix in files, "Bad layout")
        sums.append(digest(path) + "  " + path.name)
    manifest = DIST / "SHA256SUMS.txt"
    manifest.write_text("\n".join(sums) + "\n", encoding="utf-8")
    check(api(REPO + "/commits/main")["sha"] == env["GITHUB_SHA"], "Main has moved")
    previous = api(REPO + "/releases?per_page=50")
    check(not any(r["tag_name"] == tag for r in previous), "Release exists")
    check(not any(int(r["tag_name"].split(".")[-1]) >= int(tag.split(".")[-1]) for r in previous
                  if re.fullmatch(r"v1\.0\.\d+", r["tag_name"]) and not r["draft"]), "Superseded build")
    body = f"""v2rayN {version} · po0 / GGY 加白与流量查询 · 独立更新通道 {tag}

[Windows x64 下载](https://github.com/{REPO}/releases/download/{tag}/v2rayN-windows-64.zip) · [升级说明](https://github.com/{REPO}#readme)

首次从 R1 / R2 迁移请退出并备份，在新目录解压。之后可在客户端勾选 v2rayN，点击「检查并更新」。
此为非官方构建，未签名。请勿上传个人配置或查询链接。

Upstream: {version} {sha}

[上游源码](https://github.com/2dust/v2rayN/tree/{sha}) · [定制补丁及构建脚本](https://github.com/{REPO}/tree/{env['GITHUB_SHA']}) · [内核包](https://github.com/2dust/v2rayN-core-bin/tree/{CORES})
"""
    sp.run(["gh", "release", "create", tag, "--repo", REPO, "--target", env["GITHUB_SHA"],
            "--title", f"v2rayN {version} · po0 / GGY {tag}", "--notes", body,
            "--draft", *map(str, sorted(DIST.iterdir()))], check=True)
    assets = json.loads(sp.check_output(["gh","release","view",tag,"--repo",REPO,"--json","assets"]))["assets"]
    check({a["name"]: a["size"] for a in assets} == {p.name: p.stat().st_size for p in DIST.iterdir()}, "Upload incomplete")
    sp.run(["gh", "release", "edit", tag, "--repo", REPO, "--draft=false", "--latest"], check=True)


if __name__ == "__main__":
    check(env["GITHUB_REPOSITORY"] == REPO, "Unexpected repository")
    action = sys.argv[1]
    if action == "plan":
        plan()
    elif action == "publish":
        publish()
    else:
        check(action in PLATFORMS, "Unknown platform")
        prepare()
        DIST.mkdir()
        for arch in ("x64", "arm64"):
            package(action, arch)
