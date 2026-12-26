# AutoCompileUboot_ZTE

通过 GitHub Actions 自动跟踪 [fxfall/zwrt-uboot](https://github.com/fxfall/zwrt-uboot) 源码，仅在**上游有新提交时**触发并行编译全部支持机型 U-Boot（正式版 `.uimg`、单板/通用只读探针 `PROBE-RO`、零依赖静态 ARM64 musl 单文件安装器及 `zwrt-bootctl`），执行上游宿主回归测试并自动发布 GitHub Release 与 **GitHub Pages 下载门户**（**https://carrolchen.github.io/AutoCompileUboot_ZTE/**）。

> **姊妹固件站**：[CarrolChen/AutoCompileFirmware_ZTE](https://github.com/CarrolChen/AutoCompileFirmware_ZTE) · 下载门户：<https://carrolchen.github.io/AutoCompileFirmware_ZTE/>

## 工作流设计（与固件仓库一致）

本仓库由 **sync + build 两个核心工作流** 加 **pages 门户部署工作流** 组成：

| 工作流 | 文件 | 作用 |
| --- | --- | --- |
| 上游同步检测 | `.github/workflows/sync.yml` | 每 4 小时检查 `fxfall/zwrt-uboot@main` 最新提交；比对最新 Release tag 是否已包含该提交短 SHA（7 位），**有更新才调用一次 `build.yml`**，没更新约几秒退出，不占用编译额度；也可在 Actions 页面手动触发 |
| U-Boot 构建发布 | `.github/workflows/build.yml` | 由 `sync.yml` 调用（`workflow_call`）或手动 `workflow_dispatch`：`prepare`（锁定上游提交 + 暖缓存）→ `build`（分片矩阵并发编译）→ `verify-and-release`（回归测试 + 归档 + 发布 Release） |
| 下载门户部署 | `.github/workflows/pages.yml` | 每次 `Build ZWRT U-Boot` 成功结束后自动重建门户（新 Release 发布后页面立即更新）；修改门户脚本或本工作流时自动重建（**不触发编译**）；也可手动触发 |

### 触发与跳过逻辑

1. **定时/手动同步（`sync.yml`）**：读取 `git ls-remote https://github.com/fxfall/zwrt-uboot.git refs/heads/main`，若还没有任何 Release，或最新 Release tag 不匹配 `-g<上游短SHA7>`，则调用 `build.yml`；否则跳过。
2. **手动构建（`build.yml` · workflow_dispatch）**：可指定 `upstream_ref`（分支 / 标签 / 40 位 SHA）、`boards_filter`（空格或逗号分隔的 slug，留空编译全部）、`shards`（4 / 6 / 2 / 8 / 1，默认 4）、`publish_release`（默认 true）、`force_rebuild`（默认 false）。若对应上游提交已有正式 Release 且未勾选强制重编，则只做验证构建、不重复发布。
3. **推送脚本不触发编译**：向 `main` 推送门户脚本只触发 `pages.yml` 重建页面；要重新编译需等待上游同步或手动触发 `build.yml`。

## 构建流水线

### ① `prepare` — 上游锁定与缓存预热

- 解析 `upstream_ref` 为完整 SHA，并取前 7 位 `short_sha`；查询已有 Release tag 判断是否需要构建 / 发布。
- 缓存并安装宿主机依赖（优先使用 `~/.cache/apt-debs` 离线 `.deb`，命中约 1–2 秒）。
- 缓存并校验 Bootlin `aarch64--musl--stable-2025.08-1` 交叉工具链（SHA-256 固定写死在 `build.yml` 中）。
- 浅克隆上游 `fxfall/zwrt-uboot`，运行 `scripts/discover_targets.py` **自动发现全部目标**：
  - 数据来源：`tools/zwrt_zte/zwrt_boards_manifest.json`、`configs/zte_*_defconfig`、`arch/arm/dts/*.dts`、`board/zte/zx27913x/profiles/*.h`、上游 `README.md` 已验证机型段落；
  - 产出 `manifest.json`（目标元数据）与 `matrix.json`（分片矩阵 + 种子目标）；
  - 上游新增机型时无需修改本仓库配置，自动纳入构建。
- 预热共享 `ccache`：缓存未命中时，用 2–3 个代表性种子目标（一个 zx279133 正式版 + 一个 zx279133 探针版 + 一个 zx279131 正式版）编译 U-Boot 公共核心对象与宿主机工具，并编译 `zwrt-bootctl-linux-arm64`。

### ② `build` — 分片矩阵并发编译

每个分片独立 runner：

- 恢复并保存该分片的 `ccache`（`zwrt-ccache-v1-...-shard<id>-<upstream_sha>`，回退命中 seed / 历史分片缓存）；
- 运行 `scripts/build_shard.sh` 逐目标编译：
  - `ccache` 伪装目录同时覆盖目标交叉编译器与宿主机 `HOSTCC`，配合 `CCACHE_COMPILERCHECK=content`、`CCACHE_COMPRESS=1`、`NOHASHDIR=1`、固定构建目录 `O=/tmp/zwrt-uboot-build`、`SOURCE_DATE_EPOCH` 提高跨分片复用率；
  - 复用系统 `dtc`；
  - **0 编译器警告门禁**：日志中出现未白名单的 `warning:` 立即失败；
  - `mkimage` 打成 `.uimg` 后检查 **256 KiB (262144 B) 双槽上限**，超限立即失败；
  - 对正式目标调用上游 `tools/zwrt_zte/build_installer.sh` 生成静态 ARM64 musl 单文件安装器 `zwrt-uboot-install-<slug>`；
  - 输出 `metrics_shard_<id>.jsonl` 供生成 Release 说明表格；
  - 目标命名：
    - 正式版：`<slug>-<soc>-uboot<VER>-g<rev>.uimg`
    - 单板探针：`<base>-<soc>-probe-ro-uboot<VER>-g<rev>.uimg`
    - 通用探针：`<soc>-probe-uboot<VER>-g<rev>.uimg`
    - 安装器：`zwrt-uboot-install-<slug>`

### ③ `verify-and-release` — 回归测试、打包与发布

- 汇集全部分片产物，校验 `.uimg` 数量与 manifest `total_targets` 一致；
- 校验全部安装器与 `zwrt-bootctl-linux-arm64` 为 `ELF 64-bit LSB executable, ARM aarch64` 且 `statically linked`；
- 运行上游 `tools/zwrt_zte/test_zwrt_uboot_host.py` 宿主回归测试（含 C 安装器 E2E 仿真）；
- 生成发布产物：
  - 全部 `.uimg`、全部 `zwrt-uboot-install-*`、`zwrt-bootctl-linux-arm64`（散文件直链）
  - `zwrt-uboot-all-installers-g<rev>.tar.gz`
  - `zwrt-uboot-all-uimgs-g<rev>.tar.gz`
  - `zwrt-uboot-tools-g<rev>.tar.gz`
  - `zwrt-uboot-symbols-g<rev>.tar.xz`
  - `SHA256SUMS.txt`（覆盖全部发布文件）
  - `RELEASE_NOTES.md`（上游提交信息 + 目标统计 + 正式版表格含体积/余量 + 探针表）
- 发布 Release：
  - Tag：`v<uboot_ver>-g<short_sha7>`（例如 `v2026.10-gdee12b2`）；带 `boards_filter` 的手动构建发布为 `v<uboot_ver>-g<short_sha7>-custom` 预发布；
  - 标题：`ZWRT U-Boot <UBOOT_VER> (g<short7>)`（自定义过滤追加 `[Custom]`）；
  - 已存在同名 Tag 时覆盖式更新资产。

## 下载门户（GitHub Pages）

- **线上地址**：<https://carrolchen.github.io/AutoCompileUboot_ZTE/>
- **生成器**：`scripts/build_pages_site.py` + `scripts/portal_assets/{template,body,css,js}.py`；纯 Python 标准库，读取目标 manifest 与 GitHub Releases API，生成 `index.html`（单文件内嵌样式与脚本，离线可看）及辅助调试数据 `portal-data.json`。
- **页面功能**：
  1. **四张状态卡**：最新 U-Boot 发布（Tag / 版本 / 发布时间 / Release 链接）、上游提交短 SHA 与仓库链接、构建目标统计（正式版 / 单板探针 / 通用探针）、上游实机已验证机型；
  2. **四个页签**：正式版 + 单板只读探针 + 通用只读探针 + 历史发布；支持按 slug / 型号 / SoC 搜索与 SoC 下拉筛选；
  3. **目标卡片**：展示 SoC、型号、上游验证状态、硬件布局与 256 KiB 槽位余量条；提供单文件安装器、`.uimg` 原始镜像直链下载与「复制 scp 上传命令」按钮；
  4. **刷机指南**：单文件安装器（推荐）、TTL 串口纯内存试跑、工具与校验三个分栏；配套工具/归档卡片链接到全部安装器归档、工具包、SHA256SUMS.txt；
  5. 浅色 / 深色主题切换（`localStorage` 记忆）；顶部提供姊妹固件站入口。
- **首次启用前置条件**：到仓库 **Settings → Pages → Build and deployment → Source** 选择 **GitHub Actions**（`pages.yml` 中的 `configure-pages@v5` 已带 `enablement: true`，若自动开启失败请手动设置一次）。

## 目录结构

```text
AutoCompileUboot_ZTE/
├── .github/
│   └── workflows/
│       ├── sync.yml          # Sync ZWRT U-Boot Source：每 4h 检查上游，有更新才调用 build.yml
│       ├── build.yml         # Build ZWRT U-Boot：prepare → build 分片矩阵 → verify-and-release
│       └── pages.yml         # Deploy Pages Portal：构建成功后 / 门户脚本改动后部署 Pages
├── scripts/
│   ├── discover_targets.py   # 自动发现全部目标、硬件元数据与分片调度（产出 manifest.json / matrix.json）
│   ├── setup_deps.sh         # 宿主机依赖安装（.deb 缓存）
│   ├── setup_toolchain.sh    # Bootlin aarch64 musl 工具链下载、SHA-256 校验、重定位与裁剪
│   ├── build_shard.sh        # 分片编译：ccache 伪装、警告门禁、256 KiB 体积门禁、安装器与 bootctl
│   ├── verify_and_package.sh # 宿主回归测试、归档打包、SHA256SUMS.txt 与 RELEASE_NOTES.md 生成
│   ├── build_pages_site.py   # 门户生成器入口（读取 manifest + Releases，输出 index.html / portal-data.json）
│   └── portal_assets/
│       ├── __init__.py
│       ├── template.py       # index.html 外壳（内嵌 CSS / JS）
│       ├── body.py           # HTML 骨架（状态卡 / 筛选栏 / 目标卡 / 历史发布 / 指南 / 工具卡）
│       ├── css.py            # 浅色 / 深色主题样式
│       └── js.py             # 前端逻辑（主题切换、页签、搜索筛选、复制 scp 命令）
├── LICENSE                   # GPL-2.0
└── README.md
```

## 手动操作

1. **立即同步上游并编译**：Actions → **Sync ZWRT U-Boot Source** → Run workflow。若上游最新提交尚未发布，会触发 `build.yml`。
2. **手动指定构建**：Actions → **Build ZWRT U-Boot** → Run workflow，按需填写：

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `upstream_ref` | `main` | 上游分支、标签或完整 40 位 Commit SHA |
| `boards_filter` | 空 | 空格或逗号分隔的 slug（如 `g7615av5 sg350h`）；留空编译全部目标；填写后 Release 为 `-custom` 预发布 |
| `shards` | `4` | 并行分片数（4 / 6 / 2 / 8 / 1） |
| `publish_release` | `true` | 是否发布 GitHub Release |
| `force_rebuild` | `false` | 对应上游提交已发布过时是否强制重编并覆盖资产 |

3. **只刷新下载门户**：Actions → **Deploy Pages Portal** → Run workflow，或修改 `scripts/build_pages_site.py` / `scripts/portal_assets/**` / `pages.yml` 后推送 `main` 即可自动部署（不编译 U-Boot）。

## 本地验证门户

```bash
# 1) 从上游源码发现全部目标（可用上游仓库路径）
python3 scripts/discover_targets.py \
  --uboot-root /path/to/zwrt-uboot \
  --shards 1 \
  --manifest-out /tmp/manifest.json \
  --matrix-out /tmp/matrix.json

# 2) 生成门户（离线模式：传入本地 releases JSON；在线模式会请求 GitHub Releases API）
python3 scripts/build_pages_site.py \
  --manifest /tmp/manifest.json \
  --out-dir site \
  --releases-json sample-releases.json \
  --owner CarrolChen \
  --repo AutoCompileUboot_ZTE \
  --upstream-repo fxfall/zwrt-uboot \
  --sister-site https://carrolchen.github.io/AutoCompileFirmware_ZTE/

# 3) 本地预览
python3 -m http.server 8080 --directory site
```

常用参数：`--out-dir` 输出目录；`--owner` / `--repo` 仓库归属（默认从 `GITHUB_REPOSITORY` 推断）；`--upstream-repo` 上游仓库；`--sister-site` 姊妹站链接；`--pages-base` 门户基地址；`--releases-json` 本地 Release 数据（测试/离线）；`--token` GitHub Token（默认读取 `GITHUB_TOKEN`）。

## 安全提醒

刷写 U-Boot 前务必阅读 [fxfall/zwrt-uboot 官方说明](https://github.com/fxfall/zwrt-uboot#readme)：仅上游已实机验证通过的机型建议直接 `--flash`；未验证机型请优先通过 3.3V TTL 串口（仅接 GND/TX/RX，严禁接 VCC）`tftpboot` 纯内存零风险测试后再决定是否刷入 Flash。原厂校准分区严禁擦写。

## 参考与致谢

- 上游源码：[fxfall/zwrt-uboot](https://github.com/fxfall/zwrt-uboot)（GPL-2.0+）
- 流水线与发布页模板：[Nattsu39/ZWRT-uboot-builder](https://github.com/Nattsu39/ZWRT-uboot-builder)（GPL-2.0，本仓库衍生脚本与页面按其许可以 GPL-2.0 发布）
- 姊妹仓库（固件编译）：[CarrolChen/AutoCompileFirmware_ZTE](https://github.com/CarrolChen/AutoCompileFirmware_ZTE)

## License

本仓库衍生自 GPL-2.0 的 Nattsu39/ZWRT-uboot-builder，按 [GPL-2.0](LICENSE) 发布；上游 `fxfall/zwrt-uboot` 为 GPL-2.0+。
