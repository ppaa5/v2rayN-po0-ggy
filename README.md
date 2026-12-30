# v2rayN · po0 / GGY 加白版

[![构建状态](https://github.com/ppaa5/v2rayN-po0-ggy/actions/workflows/channel.yml/badge.svg)](https://github.com/ppaa5/v2rayN-po0-ggy/actions/workflows/channel.yml)

基于 [2dust/v2rayN](https://github.com/2dust/v2rayN) 的独立社区版本。支持 po0、GGY 防火墙加白、GGY 流量查询与首页余额显示。保留上一次成功查询的结果，HTTP 468 等错误会单独显示。

**[下载 Windows x64](https://github.com/ppaa5/v2rayN-po0-ggy/releases/latest/download/v2rayN-windows-64.zip)** · [Windows ARM64、Linux、macOS 和校验清单](https://github.com/ppaa5/v2rayN-po0-ggy/releases/latest)

## 首次迁移

1. 从托盘退出旧版并备份。把下载的 ZIP 完整解压到新目录。
2. Windows 便携版把原来的 `guiConfigs` 目录、`po0-ggy.private.json` 文件复制到新程序旁。可一并复制 `po0-ggy.cache.json` 保留流量缓存。使用系统数据目录的用户可沿用原位置。
3. 启动后确认标题显示 **po0/GGY 1.0.x**，再检查加白账户和流量。R1 / R2 的程序更新仍指向官方，无法直接切换到本通道。
4. 以后在「检查更新」中勾选 v2rayN，点击「检查并更新」。主程序只读取本仓库的正式版，内核和规则使用原更新源。安装前校验 SHA-256。校验清单与发行包来自同一仓库，无法代替独立签名。

应用未签名，macOS 未公证。请勿上传账户配置、加白链接、Token、日志或含个人信息的截图。凭据明文存放在本地，迁移时需单独保管。

## 更新与构建

- 每日 UTC 03:27 计划检查官方稳定版。版本未变化时跳过构建。首次使用已验证的 8.0.7 源码。新的稳定版按上游标签解析提交，应用 `channel.patch` 后测试、编译和校验六个 ZIP。任何一步失败都不会替换现有正式版。GitHub 可能延迟定时任务，公开仓库长期无活动时可能暂停调度，可在 Actions 中重新启用。
- [Actions](https://github.com/ppaa5/v2rayN-po0-ggy/actions/workflows/channel.yml) 可手动触发。版本号为 v1.0.工作流运行序号，允许跳号。应用显示的上游版本号独立保留。预置内核固定到已校验快照，运行后可独立更新。
- 每个发行页列出上游源码提交和对应定制仓库提交。获取上游提交后执行 `git submodule update --init --recursive`，再执行 `git apply /path/to/channel.patch`。使用 .NET 10 SDK。完整构建命令和版本替换见 [build.py](build.py)，可在打补丁后的源码中阅读 PO0-GGY.md。默认本地开发版本为 1.0.0。
- 如上游变动导致冲突，维护者需在新源码上合并变更并更新补丁，重新通过构建才能发布。

客户端及定制补丁采用 [GPL-3.0](LICENSE)。加白逻辑参考 [po0-clash](https://github.com/yuuuki-creation/po0-clash)。预置内核及数据来自 [v2rayN-core-bin](https://github.com/2dust/v2rayN-core-bin)，各自遵循原项目许可证。
