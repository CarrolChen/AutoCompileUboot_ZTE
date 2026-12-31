# AutoCompileUboot_ZTE

通过 GitHub Actions 自动跟踪 [fxfall/zwrt-uboot](https://github.com/fxfall/zwrt-uboot) 源码，在**上游有新提交时才触发**分片并行编译全部支持机型 U-Boot，自动执行上游宿主回归测试，并把正式版镜像、只读探针、静态 ARM64 单文件安装器与配套工具发布到 GitHub Release 和 **GitHub Pages 下载门户**。

- **仓库地址**：<https://github.com/CarrolChen/AutoCompileUboot_ZTE>
- **下载门户**：<https://carrolchen.github.io/AutoCompileUboot_ZTE/>
- **姊妹固件仓库**：[CarrolChen/AutoCompileFirmware_ZTE](https://github.com/CarrolChen/AutoCompileFirmware_ZTE) · 门户：<https://carrolchen.github.io/AutoCompileFirmware_ZTE/>

## 核心特性

- **有更新才编译**：每 4 小时检查一次 `fxfall/zwrt-uboot@main`，与最新 Release tag 中的 `-g<短SHA7>` 比对；没有新提交直接跳过，不消耗编译额度。
- **自动发现目标**：从上游 `zwrt_boards_manifest.json`、`configs/zte_*_defconfig`、DTS、板级 profile 头文件与 README 自动生成目标清单；上游新增机型无需改本仓库配置。
- **分片并行编译**：每个分片在独立 runner 上运行，通过共享/分片 `ccache`、固定构建目录与确定性时间戳提高复用率。
- **严格质量门禁**：0 编译器警告门禁、256 KiB（262144 B）镜像槽位上限门禁、上游 `test_zwrt_uboot_host.py` 宿主回归测试（含 C 安装器 E2E 仿真）。
- **完整发布资产**：正式版 `.uimg`、单板/通用只读探针 `PROBE-RO`、`zwrt-uboot-install-<slug>` 单文件安装器、`zwrt-bootctl-linux-arm64`、归档包与 `SHA256SUMS.txt`。
- **自动下载门户**：每次 `Build ZWRT U-Boot` 成功后自动重建 GitHub Pages，支持状态卡、页签筛选、搜索、256 KiB 余量条、直链下载、刷机指南、主题切换与姊妹站入口。

## 整体流程

```text
┌─────────────────────────────────────────────────────────────┐
│  sync.yml（每 4h / 手动）                                    │
│  git ls-remote fxfall/zwrt-uboot@main                       │
│  比对最新 Release tag 的 -g<短SHA7>                          │
│  无更新 → 几秒退出    有更新 → workflow_call build.yml       │
└──────────────────────────────┬──────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────┐
│  build.yml（workflow_call / workflow_dispatch）              │
│  ① prepare：锁定上游 SHA、恢复依赖/工具链缓存、               │
│     自动发现全部目标、生成分片矩阵、预热 ccache、编译 bootctl │
│  ② build：分片矩阵并发编译 → .uimg / 探针 / 安装器           │
│  ③ verify-and-release：回归测试 → 打包归档 → 发布 Release     │
└──────────────────────────────┬──────────────────────────────┘
                               ▼ 成功结束
┌─────────────────────────────────────────────────────────────┐
│  pages.yml（workflow_run / 门户脚本 push / 手动）            │
│  discover_targets.py --shards 1 生成 manifest               │
│  build_pages_site.py 拉取 Releases → 生成 index.html         │
│  upload-pages-artifact → deploy-pages                       │
└─────────────────────────────────────────────────────────────┘
```

## 工作流详解

| 工作流 | 文件 | 触发方式 | 作用 |
| --- | --- | --- | --- |
| Sync ZWRT U-Boot Source | `.github/workflows/sync.yml` | `schedule` 每 4 小时、`workflow_dispatch` | 检查上游并决定是否调用构建 |
| Build ZWRT U-Boot | `.github/workflows/build.yml` | `workflow_call`、`workflow_dispatch` | 编译、验证、打包并发布 Release |
| Deploy Pages Portal | `.github/workflows/pages.yml` | `workflow_run`（构建成功）、`push`（仅门户脚本路径）、`workflow_dispatch` | 构建并部署下载门户 |

### 1. `sync.yml` — 上游同步检测

1. 定时规则 `cron: "0 */4 * * *"`（UTC；对应北京时间 00:00 / 04:00 / 08:00 / 12:00 / 16:00 / 20:00）。
2. 执行 `git ls-remote https://github.com/fxfall/zwrt-uboot.git refs/heads/main` 获取上游最新提交 SHA 与前 7 位短 SHA。
3. 查询本仓库最新 Release tag：
   - 还没有任何 Release → 触发编译；
   - tag 以 `-g<上游短SHA7>` 结尾（允许自定义后缀）→ 已包含最新提交，跳过；
   - 否则 → 调用 `build.yml`（`upstream_ref: main`、`publish_release: true`、`force_rebuild: false`）。
4. 同时只运行一个 sync 任务（`concurrency.group: zwrt-uboot-sync`）。

### 2. `build.yml` — U-Boot 构建与发布

#### 输入参数

| 参数 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `upstream_ref` | string | `main` | 上游分支、标签或完整 40 位 Commit SHA |
| `boards_filter` | string | 空 | 空格或逗号分隔的目标 slug（如 `g7615av5 sg350h`）；留空编译全部；填写后发布为 `-custom` 预发布 |
| `shards` | string / choice | `4` | 并行分片数；手动触发可选 `4 / 6 / 2 / 8 / 1` |
| `publish_release` | boolean | `true` | 是否发布 GitHub Release |
| `force_rebuild` | boolean | `false` | 对应上游提交已发布过时是否强制重编并覆盖资产 |

#### `prepare` — 上游锁定与缓存预热

- 把 `upstream_ref` 解析为完整 SHA，并取 7 位短 SHA；通过 `gh release list` 查找是否已有 `-g<短SHA>` 的 Release。
- 判定逻辑：
  - `workflow_call`（来自 sync）：若已有 Release 则直接跳过构建；否则按 `publish_release` 决定是否发布；
  - `workflow_dispatch`：若已有正式 Release 且未勾选 `force_rebuild`、且非自定义过滤，则只做验证构建不重复发布；
  - 其他兜底情况：仅在尚无 Release 时发布。
- 缓存与安装宿主机依赖（`~/.cache/apt-debs` 离线 `.deb`，命中约 1–2 秒）。
- 缓存并校验 Bootlin 交叉工具链 `aarch64--musl--stable-2025.08-1`（SHA-256 写入 `build.yml`）。
- 浅克隆上游 `fxfall/zwrt-uboot`，执行 `scripts/discover_targets.py`：
  - 产出 `build-metadata/manifest.json`（目标元数据）与 `matrix.json`（分片矩阵 + 种子目标）；
  - 计算 Release tag：`v<uboot_ver>-g<short_sha7>`，自定义过滤为 `v<uboot_ver>-g<short_sha7>-custom`。
- 预热共享 `ccache`：缓存未命中时用 2–3 个代表性种子目标（zx279133 正式版 + zx279133 探针版 + zx279131 正式版）编译公共核心与宿主机工具，并编译 `zwrt-bootctl-linux-arm64`。

#### `build` — 分片矩阵并发编译

- 按 `matrix.json` 为每个分片启动独立 runner，每个 runner：
  - 恢复 apt 缓存、工具链缓存与分片 `ccache`（回退命中 seed / 历史分片缓存）；
  - 执行 `scripts/build_shard.sh` 编译本分片目标；
  - 上传 `shard-out` 构建产物（保留 1 天）。
- `build_shard.sh` 关键机制：
  - `ccache` 伪装目录同时覆盖 `aarch64-buildroot-linux-musl-gcc` 与宿主机 `gcc/cc/g++`；
  - `CCACHE_COMPILERCHECK=content`、`CCACHE_COMPRESS=1`、`CCACHE_NOHASHDIR=1`、固定 `O=/tmp/zwrt-uboot-build`；
  - 使用上游提交时间戳作为 `SOURCE_DATE_EPOCH`，提高命中率与可复现性；
  - **0 警告门禁**：编译日志出现未白名单的 `warning:` 立即失败；
  - **256 KiB 门禁**：`mkimage` 打包后 `.uimg` 超过 `262144` 字节立即失败；
  - 对正式目标调用上游 `tools/zwrt_zte/build_installer.sh` 生成静态 ARM64 musl 单文件安装器；
  - 输出 `metrics_shard_<id>.jsonl` 供生成 Release 说明表格。

#### `verify-and-release` — 回归、打包与发布

- 汇集全部产物，校验 `.uimg` 数量与 `manifest.total_targets` 一致。
- 校验所有安装器与 `zwrt-bootctl-linux-arm64` 为静态链接的 `ARM aarch64` ELF。
- 运行上游 `tools/zwrt_zte/test_zwrt_uboot_host.py` 宿主回归测试（含 C 安装器 E2E 仿真）；执行前由 `scripts/hotfix_upstream_host_test.py` 做幂等兼容热修（`dummy` / `f_uimg` → 已生成的 `uimg`；按上游 DTS 驱动的 NAND gating 规则校正 DENALI_NAND 断言）与标准库静态未定义变量预检，确保上游测试脚本的笔误或过时断言不会以 `NameError`/`AssertionError` 形式阻断打包与发布。
- 生成发布资产：
  - 按机型散文件：全部 `.uimg`、全部 `zwrt-uboot-install-*`、`zwrt-bootctl-linux-arm64`
  - `zwrt-uboot-all-installers-g<rev>.tar.gz`（全部安装器）
  - `zwrt-uboot-all-uimgs-g<rev>.tar.gz`（全部镜像与探针）
  - `zwrt-uboot-tools-g<rev>.tar.gz`（`zwrt-bootctl` 及上游辅助脚本）
  - `zwrt-uboot-symbols-g<rev>.tar.xz`（符号表）
  - `SHA256SUMS.txt`（覆盖全部发布文件）
  - `RELEASE_NOTES.md`（作为 Release 正文；内含上游提交信息、目标统计、正式版体积/余量表格与探针表）
- 发布方式：`gh release create`（正式版 `--latest`，自定义过滤 `--prerelease`）或已存在 tag 时 `gh release edit` + `gh release upload --clobber` 覆盖更新。

### 3. `pages.yml` — 下载门户部署

- **触发条件**：
  - `workflow_run`：`Build ZWRT U-Boot` 完成且结论为 `success`；
  - `push` 到 `main`，仅路径 `scripts/build_pages_site.py`、`scripts/portal_assets/**`、`.github/workflows/pages.yml`；
  - `workflow_dispatch` 手动触发。
- **构建步骤**：
  1. 检出本仓库与上游 `fxfall/zwrt-uboot@main`；
  2. 运行 `discover_targets.py --shards 1` 生成当前上游的完整目标 manifest；
  3. 运行 `build_pages_site.py`，传入 manifest、仓库信息、上游仓库、姊妹站地址与 Pages 基地址；生成器通过 GitHub API 拉取 Releases 并按 Release tag/资产命名归类；
  4. 上传 `site/` 为 Pages artifact 并部署。
- **权限**：`contents: read`、`pages: write`、`id-token: write`；并发组 `pages`。
- **首次前置条件**：仓库 **Settings → Pages → Build and deployment → Source** 需选择 **GitHub Actions**（`configure-pages@v5` 已设置 `enablement: true`，若自动开启失败需手动选择一次）。

## 产物命名规则

| 类型 | 命名格式 | 示例 |
| --- | --- | --- |
| 正式版镜像 | `<slug>-<soc>-uboot<VER>-g<rev>.uimg` | `g7615av5-zx279133-uboot2026.10-gdee12b2.uimg` |
| 单板只读探针 | `<base>-<soc>-probe-ro-uboot<VER>-g<rev>.uimg` | `g7615av5-zx279133-probe-ro-uboot2026.10-gdee12b2.uimg` |
| 通用只读探针 | `<soc>-probe-uboot<VER>-g<rev>.uimg` | `zx279133-probe-uboot2026.10-gdee12b2.uimg` |
| 单文件安装器 | `zwrt-uboot-install-<slug>` | `zwrt-uboot-install-g7615av5` |
| Release tag | `v<uboot_ver>-g<short_sha7>`（自定义加 `-custom`） | `v2026.10-gdee12b2` |
| Release 标题 | `ZWRT U-Boot <VER> (g<short7>)`（自定义加 `[Custom]`） | `ZWRT U-Boot 2026.10 (gdee12b2)` |

## 下载门户

- **线上地址**：<https://carrolchen.github.io/AutoCompileUboot_ZTE/>
- **生成器组成**：
  - `scripts/build_pages_site.py`：数据采集与 CLI；
  - `scripts/portal_assets/template.py`：`index.html` 外壳，内嵌 CSS/JS；
  - `scripts/portal_assets/body.py`：页面 HTML 骨架；
  - `scripts/portal_assets/css.py`：浅色/深色主题样式；
  - `scripts/portal_assets/js.py`：主题切换、页签、搜索筛选、复制 scp 命令。
- **输出**：`index.html`（单文件，离线可看）与 `portal-data.json`（调试/辅助数据）。

### 页面功能

1. **状态卡（4 张）**
   - 最新 U-Boot 发布：Tag、版本、发布时间与 Release 链接；
   - 上游提交：短 SHA 与 `fxfall/zwrt-uboot` 链接；
   - 构建目标统计：正式版 / 单板探针 / 通用探针数量；
   - 上游实机已验证机型列表（来自上游 README/清单，解析为空时回退到默认验证机型）。
2. **页签与筛选**
   - 四个页签：**正式版**、**单板只读探针**、**通用探针**、**历史发布**；
   - 搜索框按 slug / 型号 / SoC 实时过滤，SoC 下拉框按 `zx279133 / zx279132 / zx279131` 筛选。
3. **目标卡片**
   - 展示 slug、型号、SoC、正式版/探针徽标、上游实机验证徽标、硬件布局（`3m` / `2m` / `2m-512k`）；
   - 展示 `.uimg` 体积与 **256 KiB 槽位余量条**（≥16 KiB 绿、≥4 KiB 黄、其余红）；
   - 提供「下载单文件安装器」「下载 `.uimg` 原始镜像」按钮；
   - 「复制 scp 上传命令」按钮会展开并复制对应的 WinSCP/scp 上传与执行命令。
4. **刷机指南（3 个分栏）**
   - 单文件安装器（推荐）：上传 `/tmp/` → `--check` 预检 → `--flash` 写入；
   - TTL 串口纯内存试跑：3.3V USB-TTL → `tftpboot` → `bootm` 验证；
   - 工具与校验：辅助工具归档、`zwrt-bootctl`、`SHA256SUMS.txt`。
5. **配套工具卡**：全部单文件安装器归档、辅助工具包、校验文件直链（取最新 Release）。
6. **其他**：浅色/深色主题切换（`localStorage` 记忆）、页脚与顶部姊妹固件站入口。

### 本地生成与预览

```bash
# 1) 发现全部目标
python3 scripts/discover_targets.py \
  --uboot-root /path/to/zwrt-uboot \
  --shards 1 \
  --manifest-out /tmp/manifest.json \
  --matrix-out /tmp/matrix.json

# 2) 离线生成门户（使用本地 releases JSON 测试）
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

`build_pages_site.py` 参数：

| 参数 | 必填 | 说明 |
| --- | --- | --- |
| `--manifest` | 是 | `discover_targets.py` 生成的 manifest JSON |
| `--out-dir` | 是 | 输出目录（写入 `index.html` 与 `portal-data.json`） |
| `--owner` | 否 | 仓库 owner，默认取 `GITHUB_REPOSITORY_OWNER` 或 `CarrolChen` |
| `--repo` | 否 | 仓库名，默认从 `GITHUB_REPOSITORY` 推断或 `AutoCompileUboot_ZTE` |
| `--upstream-repo` | 否 | 上游仓库，默认 `fxfall/zwrt-uboot` |
| `--sister-site` | 否 | 姊妹固件站链接 |
| `--pages-base` | 否 | 门户基地址，默认 `https://<owner>.github.io/<repo>/` |
| `--releases-json` | 否 | 本地 Release JSON（离线/测试模式，不请求 API） |
| `--token` | 否 | GitHub Token，默认读取 `GITHUB_TOKEN`（用于提高 API 限额） |

## 仓库目录结构

```text
AutoCompileUboot_ZTE/
├── .github/
│   └── workflows/
│       ├── sync.yml          # 上游同步检测：每 4h，有更新才调用 build.yml
│       ├── build.yml         # 构建发布：prepare → build 分片矩阵 → verify-and-release
│       └── pages.yml         # 门户部署：构建成功后 / 门户脚本改动后 / 手动
├── scripts/
│   ├── discover_targets.py   # 自动发现目标、硬件元数据与分片调度
│   ├── setup_deps.sh         # 宿主机依赖安装（.deb 缓存）
│   ├── setup_toolchain.sh    # Bootlin aarch64 musl 工具链下载、校验、重定位与裁剪
│   ├── build_shard.sh        # 分片编译：ccache、警告门禁、256 KiB 门禁、安装器、bootctl
│   ├── verify_and_package.sh # 宿主回归测试、归档打包、SHA256SUMS.txt 与发布说明生成
│   ├── build_pages_site.py   # 门户生成器入口
│   └── portal_assets/
│       ├── __init__.py
│       ├── template.py       # HTML 外壳（内嵌 CSS/JS）
│       ├── body.py           # 页面骨架
│       ├── css.py            # 浅色/深色样式
│       └── js.py             # 前端交互
├── LICENSE                   # GPL-2.0
└── README.md
```

## 首次启用与日常使用

### 首次启用

1. 确认仓库已启用 Actions（默认启用）。
2. 打开 **Settings → Pages → Build and deployment → Source**，选择 **GitHub Actions**。
3. （可选）立即验证构建：`Actions → Build ZWRT U-Boot → Run workflow`，保持默认参数（编译全部目标、发布 Release）。
4. 构建成功后 `Deploy Pages Portal` 会自动运行并部署门户；也可手动运行 `Actions → Deploy Pages Portal → Run workflow`。

### 日常操作

| 场景 | 操作 |
| --- | --- |
| 等待自动跟踪上游 | 无需操作；`sync.yml` 每 4 小时检查，上游有新提交才触发构建 |
| 立即检查上游并编译 | Actions → **Sync ZWRT U-Boot Source** → Run workflow |
| 手动指定分支/标签/SHA 编译 | Actions → **Build ZWRT U-Boot** → Run workflow，填写 `upstream_ref` |
| 只编译部分机型（预发布） | 在 `boards_filter` 填 slug，如 `g7615av5 sg350h`；Release 带 `-custom` 标记为预发布 |
| 强制重编已有提交并覆盖资产 | 手动构建时勾选 `force_rebuild = true` |
| 只刷新下载门户（不编译） | Actions → **Deploy Pages Portal** → Run workflow；或推送门户脚本自动触发 |

## 排障说明

- **`Deploy Pages Portal` 在 `Configure Pages` 步骤失败**：仓库尚未开启 Pages，按「首次启用」第 2 步选择 GitHub Actions 后重跑即可。
- **`Sync` 显示跳过**：说明最新 Release tag 已包含上游最新提交（`-g<短SHA7>` 匹配），属正常行为。
- **`Verify, Package & Publish Release` 报 `NameError`（如 `dummy`、`f_uimg`）**：上游 `test_zwrt_uboot_host.py` 的 PROBE-RO / SR1010 用例误用未定义变量名；`scripts/hotfix_upstream_host_test.py` 会在执行宿主测试前自动完成已知热修（统一改用已生成的 `uimg`），并用标准库 `symtable` 做未定义全局变量预检；若上游出现新的变量笔误，会在打包阶段直接给出明确的未定义变量列表，按提示补充窄范围热修后推送即可。
- **`Verify, Package & Publish Release` 报 `AssertionError: Unexpected DENALI_NAND=n defconfigs`**：上游 `d0bce4e` 起按 DTS 对纯 SPI-NAND 正式版关闭 DENALI_NAND，但宿主测试仍只允许 `zte_sr1010_defconfig` 关闭；`scripts/hotfix_upstream_host_test.py` 已增加幂等热修，校验 PROBE-RO 与 Denali/双 NAND 正式版保持 `DENALI_NAND=y`，并允许纯 SPI-NAND 正式版关闭 `DENALI_NAND`。
- **`Deploy Pages Portal` 失败或被跳过**：若 `Verify, Package & Publish Release` 失败，Release 不会发布，门户部署会因 `workflow_run` 条件被跳过；先修复前置构建失败，门户会在成功构建后自动重建。
- **手动构建跑了但没有新 Release**：对应上游提交已有正式 Release，且未勾选 `force_rebuild` 或填写 `boards_filter`；此时仅执行验证构建。
- **某目标在 256 KiB 门禁失败**：说明该目标 `.uimg` 超过上游双槽上限，需要上游缩减体积或调整配置，构建会直接失败阻止发布。
- **缓存不命中**：`ccache` 已按工具链、runner 架构与 CPU 核数分 key；首次构建缓存较慢，后续会自动命中。

## 安全提醒

刷写 U-Boot 前务必阅读 [fxfall/zwrt-uboot 官方说明](https://github.com/fxfall/zwrt-uboot#readme)：

- 仅上游已实机验证通过的机型建议直接 `--flash`；
- 未验证机型请优先使用 3.3V USB-TTL（仅接 GND/TX/RX，**严禁接 VCC**）通过 `tftpboot` 纯内存试跑，确认串口日志与探测结果后再决定是否刷入 Flash；
- 原厂校准分区严禁擦写。

## 参考与许可

- 上游源码：[fxfall/zwrt-uboot](https://github.com/fxfall/zwrt-uboot)（GPL-2.0+）
- 流水线与发布页参考：[Nattsu39/ZWRT-uboot-builder](https://github.com/Nattsu39/ZWRT-uboot-builder)（GPL-2.0）
- 本仓库衍生脚本与页面按 [GPL-2.0](LICENSE) 发布。
