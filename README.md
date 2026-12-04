# IK-Q3000-OpenWRT

爱快 IK-Q3000（MT7981，无线 Filogic）固件构建仓库。镜像使用原厂 iKuai U-Boot 的 NAND 布局，包含 Wooposit SGM7000I-S24W4GH 的识别与三字节读缓存地址修复。

| CI 目标 | OpenWrt 源码 | Linux | 软件包格式 |
| --- | --- | --- | --- |
| `24.10` | `v24.10.8` | 6.6 | IPK |
| `25.12` | `v25.12.6` | 6.12 | APK |
| `main` | 构建时最新 `main` | 当前适配 6.18 | APK |

24.10 用于兼容性验证。主线切换 Linux 系列时，构建会要求为新内核添加 Wooposit 补丁。

## 构建

在 GitHub Actions 的 **Build IK-Q3000 firmware** 中运行工作流，选择单个版本或 `all`。`prepare_only` 检查软件包是否都能被 Kconfig 选入。在 Linux 或 WSL 的 Linux 文件系统也可运行：

```bash
bash scripts/build.sh 25.12 prepare
bash scripts/build.sh 25.12 build
```

每条构建线独立输出 factory、sysupgrade、内存启动 FIT、软件包清单、配置、源码提交记录和 SHA-256。使用前先核对镜像适用机型和分区布局。现有 Q3000 OpenWrt 系统使用对应的 `sysupgrade`，原厂 U-Boot 的 UBI 恢复流程使用 `factory`，串口 TFTP 的 RAM 启动使用 `initramfs-kernel`。

GitHub Actions 的稳定版任务使用 OpenWrt 同版本发布的官方交叉工具链，下载后按 `config/toolchains.lock` 校验。主线从源码构建工具链。需要在本地复用官方工具链时，可在准备阶段设置 `USE_STABLE_TOOLCHAIN=1`。

## 软件和存储

- PassWall 使用 nftables 和 Xray。OpenClash 提供 LuCI 插件，Mihomo 核心通过 OpenClash 按需下载。原厂 64 MiB 布局下，在下载核心前可启用 OpenClash 的「小闪存模式」，核心和 GEOIP 数据会放在 `/tmp`，重启后需要重新下载。也可使用具备足够空间的外接存储。为不同服务指定监听端口后再启用代理和 DNS 服务。
- SmartDNS、AdGuardHome、TurboACC 和 Argon 主题预装。TurboACC 使用 OpenWrt 的流量卸载和 BBR。Argon 可在 LuCI 的语言和界面选项里启用。
- 分区扩容（`luci-app-partexp`）、系统 → 挂载点（`block-mount`）、磁盘管理（`luci-app-diskman`）和 ext4 工具预装。Extroot 需要系统可识别的额外块设备。分区管理器的格式化和扩容操作只适用于选定的块设备。
- 原厂 UBI 从 `0x580000` 开始，长度 **64 MiB**。CI 会检查 factory 镜像大小、NAND 几何和 `kernel`、`rootfs`、`rootfs_data` 卷。内部 NAND 改用更大的系统分区需要匹配的 U-Boot 与设备树布局，属于单独的硬件方案。

## 来源

- Q3000 的原厂布局设备树来自 [Osilvfe/ikuai-q3000-openwrt](https://github.com/Osilvfe/ikuai-q3000-openwrt/tree/f73e80a2be99c09d6ef1749664ce127eb7cccecd)。
- NAND 修复来自 [mainarchitech/openwrt-wr3000k-wodposit](https://github.com/mainarchitech/openwrt-wr3000k-wodposit/tree/41ab417357fed4fac316f3282a44ddde6ae3b591)。6.12.74 的驱动路径曾在 Q3000 上验证。这里的 6.6 和 6.18 是针对各自内核接口的移植。
- 插件上游提交记录在 `config/feeds.lock`。AdGuardHome、SmartDNS、Xray 以及系统组件使用所选版本的 OpenWrt 官方 feeds。
