# 茂哥TV 测速工具

<div align="center">

**批量测速直播源 → 死链探测 → 清晰度实测 → 一键出成品**

Windows x64 单文件桌面工具，无需安装 Python。

[下载最新版](https://github.com/lml1971/MaogeTV-SpeedTool/releases) · [茂哥盲猜](https://github.com/lml1971/MaogeGuess) · [问题反馈](https://github.com/lml1971/MaogeTV-SpeedTool/issues)

</div>

---

## 这是什么

手上攒了一堆直播源，哪个能播、哪个快、哪个真 1080p，靠眼睛看不出来。这个工具就在本机把源批量过一遍：先探死链，再抓流看真实清晰度，然后按本机首包速度排序，顺手把废源删掉——最后直接给你一份能用的 txt / m3u。

## 功能

- **批量测速**：默认全量过一遍、不抽样，按本机首包耗时排序，快的排前面；可设超时、并发、总预算、条数上限
- **死链探测**：三档策略（本机打不开就删 / 只删彻底死链 / 不删除），组播 `rtp/udp` 源始终保留
- **清晰度实测**：ffprobe 抓流读真实帧高，虚标的按实测结果排序；首次使用如未装 FFprobe 会询问是否自动下载
- **卡顿过滤**：首包过慢或测速失败的源可自动剔除
- **源文件灵活**：递归读取目录里的 txt / m3u / m3u8，可多选、可加在线地址
- **一键出成品**：清洗、归一、去重、分组后生成 `TV.txt` + `TV.m3u`；所有源都归类，认不出的沿用上游分组，上游也没有分组的归入「其他」，无置顶分组
- **看得见的过程**：分阶段进度、速度、剩余时间，运行日志实时滚动
- **在线更新**：检测新版本，支持加速镜像下载
- **窗口自适应**：按屏幕大小自动定尺寸，可手动拖拽缩放；标题旁「欢迎使用茂哥影视」点击直达

## 使用

1. 到 [Releases](https://github.com/lml1971/MaogeTV-SpeedTool/releases) 下载 `MaogeTV-SpeedTool.exe`，双击运行（单文件，无需安装）
2. 「测试源目录」选放源文件的文件夹，「输出目录」选成品放哪
3. 左侧勾选要测的源文件（可全选），需要时在「在线源地址」里一行填一个 URL
4. 右侧「基本设置」选死链处理、清晰度门槛、排序方式等；「高级设置」可细调三组超时 / 并发 / 预算
5. 点「开始测速」，跑完自动在输出目录生成 `TV.txt` 与 `TV.m3u`

## 从源码构建

```bash
python -m pip install pyinstaller
pyinstaller --noconfirm --clean MaogeTV-SpeedTool.spec
# 产物：dist/MaogeTV-SpeedTool.exe
```

GitHub Actions（`.github/workflows/build-speedtool.yml`）在合并/推送到 `main` 时自动把 `APP_VERSION` 递增一个补丁号、提交并打 `speedtool-v*` 标签，然后打包发布；手动推送 `speedtool-v*` 标签同样可以触发。**每次只保留最新一版发布**，旧 release / tag 自动删除。

## 目录结构

```
.
├── maoge_speedtool.py        # 主程序：图形界面 + 测速管线 + 在线更新
├── scripts/                  # 聚合管线：抓取、归一、分组、去重、产出
│   ├── aggregate.py          # 核心编排
│   ├── normalize_tv.py       # 清洗与双格式产出
│   ├── speed_test_lite.py    # 首包测速
│   ├── probe_resolution.py   # ffprobe 清晰度实测
│   ├── validate_lite.py      # 死链探测
│   └── ...                   # 其余模块见脚本内注释
├── channel_alias.txt         # 频道别名归一
├── channel_groups.txt        # 分组规则
├── group_blacklist.txt       # 组名黑名单
├── name_blacklist.txt        # 频道名黑名单
├── logo_index.txt            # 台标离线索引
├── settings.txt              # 测速 / 清晰度 / 校验默认开关
├── assets/                   # 程序图标（Maoge 头像）
├── MaogeTV-SpeedTool.spec    # PyInstaller 单文件配置
└── LICENSE
```

## 相关工具

- **茂哥盲猜**：一条能播的链接盲猜同服务器其它频道，见 [lml1971/MaogeGuess](https://github.com/lml1971/MaogeGuess)
- **茂哥点播 & 直播源接口**：[lml1971/tv](https://github.com/lml1971/tv)

---

## 许可证

[MIT](LICENSE) © 2026 lml1971

---

> ⚠️ 仅供学习研究与技术交流，直播源均来自公开网络，不保证稳定性与合法性，请遵守当地法律法规。
