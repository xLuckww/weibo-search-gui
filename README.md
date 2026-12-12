<p align="center">
  <img src="weibo_gui/assets/icon.png" width="96" height="96" alt="微博搜索爬虫" />
</p>

<h1 align="center">微博搜索爬虫 GUI</h1>

<p align="center">
  基于 <a href="https://github.com/dataabc/weibo-search">dataabc/weibo-search</a> 二次开发的跨平台桌面应用（PySide6 + QML + Scrapy + SQLite），<br/>
  让不熟悉代码的用户也能轻松批量采集、检索与导出微博数据。
</p>

---

## 界面预览

### 实时进度与状态监控
![进行中页面](docs/screenshots/running.png)

### 本地结果库、多维筛选与详情预览
![结果库页面](docs/screenshots/results.png)

### 任务队列管理与深色外观
![队列页面（深色模式）](docs/screenshots/queue-dark.png)

---

## 功能特性

- **原生跨平台界面**：支持 Windows 与 macOS，支持跟随系统、浅色与深色外观切换
- **任务队列调度**：一次编排多个任务（关键词组 + 日期范围等），按顺序逐个关键词自动爬取，支持调整顺序、暂停、跳过、停止，以及失败/中断关键词一键重跑
- **实时进度监控**：展示本次爬取条数、关键词进度、近 1 分钟速度、已用时、关键词状态标签、实时结果列表与可展开的运行日志
- **本地 SQLite 结果库**：所有抓取结果统一去重入库，支持按关键词（多选合并）、正文/昵称、发布时间、最低互动数、用户认证类型筛选与排序，支持查看完整详情、按关键词清理或一键清空结果库
- **高性能流式导出**：支持将当前筛选结果导出为 CSV 或 Excel（`.xlsx`），大数据量下依然流畅稳定
- **灵活的爬取控制**：
  - 支持微博类型、包含内容、发布地区（省/直辖市）、每个关键词数量上限等精细筛选
  - 每个关键词自动输出去重后的本地 CSV 文件，可选同步下载原图与视频
  - 设置页提供「抓取 IP 属地」开关，关闭后可大幅减少请求量、提升速度并降低限流风险
  - 自动检测 Cookie 失效、访客系统跳转、风控拦截与网络异常，Cookie 失效时自动暂停队列并提示，不静默误判为完成

---

## 下载使用

从 [Releases](../../releases) 页面（或 [Actions](../../actions) 构建产物）下载对应系统的版本：

| 系统 | 文件 | 说明 |
|------|------|------|
| Windows 10+ | `微博搜索爬虫-Windows.zip` | 解压后运行文件夹中的 `微博搜索爬虫.exe` |
| macOS 11+ | `微博搜索爬虫-macOS.zip` | 解压得到 `微博搜索爬虫.app`；首次打开若提示未签名，可右键「打开」或在「系统设置 → 隐私与安全性」点击「仍要打开」 |

### 获取 Cookie

1. 打开浏览器登录 [weibo.com](https://weibo.com)
2. 按 `F12` 打开开发者工具
3. 切换到「网络」(Network) 标签
4. 刷新页面，点击左侧的 `weibo.com` 请求
5. 在请求头 (Request Headers) 中找到 `Cookie`，整行复制

   <img width="1270" height="758" alt="获取 Cookie 示例" src="https://github.com/user-attachments/assets/bc70ce32-8acb-466f-b3f7-ec03fcd85785" />

6. 粘贴到程序「设置」页的 Cookie 输入框，可点击「检测是否有效」确认

### 使用步骤

1. 在「设置」页粘贴 Cookie，按需调整保存位置、下载延迟与是否抓取 IP 属地（修改后自动保存）
2. 点击左下角「新建任务」，填写关键词（每行一个，支持 `#话题#`，也可从 `.txt` 文件导入）、日期范围和筛选条件
3. 选择「立即开始」，或「加入队列」后在「队列」页调整执行顺序再开始
4. 在「进行中」查看实时采集进度，在「结果库」筛选、预览详情并导出 CSV / Excel

### 文件位置

| 运行方式 | 结果文件（CSV、图片、视频） | 设置与结果库（settings.json、data.db） |
|------|------|------|
| Windows | exe 所在目录下的 `结果文件/` | exe 所在目录 |
| macOS | `~/Documents/微博搜索爬虫/结果文件/` | `~/Library/Application Support/微博搜索爬虫/` |
| 源码运行 | 项目目录下的 `结果文件/` | 项目目录 |

结果文件位置可在「设置」中修改。每个关键词对应一个子文件夹，图片和视频分别保存在其中的 `images/`、`videos/` 目录下；重跑同一关键词时会自动按微博 ID 去重。

---

## 从源码运行

```bash
# 克隆项目
git clone https://github.com/xLuckww/weibo-search-gui.git
cd weibo-search-gui

# 安装依赖（Python 3.10+，推荐 3.12）
pip install -r requirements.txt

# 启动 GUI
python gui.py

# 运行测试
python -m unittest discover -s tests -t .
```

### 项目结构

| 路径 | 说明 |
|------|------|
| `weibo/` | Scrapy 微博搜索爬虫（解析、细分递归、去重与 CSV/媒体管道） |
| `weibo_gui/` | 桌面应用核心：任务队列调度、SQLite 结果库、爬虫子进程管理、流式导出等 |
| `weibo_gui/qml/` | 界面视图与组件（PySide6 + Qt Quick/QML） |
| `weibo_gui/assets/` | 跨平台应用图标资源（`icon.png` / `icon.icns` / `icon.ico`） |
| `gui.py` | 程序统一入口（无参数启动界面，`--crawl` 作为爬虫子进程运行） |
| `tests/` | 单元测试与回归测试 |

界面每次运行一个关键词时，会以 `--crawl` 参数启动程序自身作为独立爬虫子进程，实时进度、状态与异常信息通过子进程标准输出中的结构化事件行回传给界面。

---

## 打包为可执行文件

```bash
pip install pyinstaller

# Windows
python build_exe.py

# macOS
python3 build_mac.py
```

打包完成后在 `dist/` 目录下：Windows 为 `微博搜索爬虫/` 文件夹（分发时整体压缩），macOS 为 `微博搜索爬虫.app`。

推送到 `master` 分支后，GitHub Actions 会自动运行单元测试并构建 Windows 与 macOS 版本，可在 [Actions](../../actions) 页面下载构建产物。

---

## 输出字段

| 字段 | 说明 |
|------|------|
| `id` | 微博的数字 ID |
| `bid` | 微博的 BID |
| `user_id` | 发布者用户 ID |
| `用户昵称` | 发布者昵称 |
| `微博正文` | 微博完整正文内容 |
| `头条文章url` | 头条文章链接 |
| `发布位置` | 发布位置信息 |
| `艾特用户` | `@` 的用户昵称 |
| `话题` | `#话题#` |
| `转发数` / `评论数` / `点赞数` | 互动数据 |
| `发布时间` | 标准化发布时间 |
| `发布工具` | 如 iPhone 客户端、微博网页版等 |
| `微博图片url` | 微博原图链接 |
| `微博视频url` | 微博视频链接 |
| `retweet_id` | 转发微博的原微博 ID |
| `ip` | 发布 IP 属地（可在设置中按需开启或关闭） |
| `user_authentication` | 用户认证类型：蓝V / 黄V / 红V / 金V / 普通用户 |
| `会员类型` / `会员等级` | 微博会员信息 |

> 通过「结果库」导出的 CSV / Excel 文件会在首列额外包含 `关键词` 字段，方便多关键词合并分析。

---

## 致谢

本项目基于 [dataabc/weibo-search](https://github.com/dataabc/weibo-search) 开发，感谢原作者的贡献。

## 幕后故事

最开始使用 [dataabc/weibo-search](https://github.com/dataabc/weibo-search) 是为了我写小论文的数据提供工具支持，但是每次使用时都要重新去 `settings` 文件修改配置，并且在我把文件发给我的同门和室友他们使用时，考虑到他们没有编程基础，并且部署环境什么的比较麻烦，遂二次开发出 GUI 界面并打包成 macOS 和 Windows 可以直接使用的软件，方便没有编程基础的人也可以直接使用。
