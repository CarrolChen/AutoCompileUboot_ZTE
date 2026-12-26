# AutoCompileUboot_ZTE

利用 GitHub Actions 自动跟踪 [fxfall/zwrt-uboot](https://github.com/fxfall/zwrt-uboot) 源码，云编译中兴 ZX279133 / ZX279132 / ZX279131 光猫的 zwrt-uboot 引导程序（`.uimg` 镜像、静态 ARM64 musl 单文件安装器、PROBE-RO 只读探针），并发布 GitHub Release 与 GitHub Pages 下载门户。

> 🚧 **仓库建设中**：当前仅为 README 占位，工作流、脚本与下载页将在后续提交。

## 参考与致谢

- 上游源码：[fxfall/zwrt-uboot](https://github.com/fxfall/zwrt-uboot)（GPL-2.0+）
- 流水线与发布页模板：[Nattsu39/ZWRT-uboot-builder](https://github.com/Nattsu39/ZWRT-uboot-builder)（GPL-2.0）及其 [GitHub Pages 门户](https://nattsu39.github.io/ZWRT-uboot-builder/)
- 姊妹仓库（固件编译）：[CarrolChen/AutoCompileFirmware_ZTE](https://github.com/CarrolChen/AutoCompileFirmware_ZTE)
