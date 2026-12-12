<p align="center">
  <img src="weibo_gui/assets/icon.png" width="88" height="88" alt="微博搜索爬虫" />
</p>

# 微博搜索爬虫 GUI

本项目基于 [dataabc/weibo-search](https://github.com/dataabc/weibo-search) 二次开发，为其添加了图形界面，让不熟悉代码的用户也能轻松使用。

## 功能

- 图形界面操作，支持 Windows 和 macOS，跟随系统浅色/深色外观
- **任务队列**：一次排好多个任务（关键词组 + 日期范围等），按顺序逐个关键词自动运行，可暂停、跳过、停止
- **实时进度**：本次条数、关键词进度、速度、用时，以及每个关键词的状态和实时结果
- **结果库**：所有结果统一存入本地数据库，可按关键词（可多选合并）、正文、时间、互动数、认证类型搜索筛选，查看详情，导出 CSV / Excel
- 支持指定搜索时间范围、微博类型、内容类型、地区筛选，以及每个关键词的结果数量上限
- 每个关键词照常生成 CSV 文件，可选下载图片和视频
- Cookie 失效时自动暂停队列并提示；失败或中断的关键词可一键重跑

## 下载使用

从 [Releases](../../releases) 页面（或 Actions 构建产物）下载对应系统的版本：

| 系统 | 文件 | 说明 |
|------|------|------|
| Windows 10+ | `微博搜索爬虫-Windows.zip` | 解压后运行文件夹中的 `微博搜索爬虫.exe` |
| macOS 11+ | `微博搜索爬虫-macOS.zip` | 解压得到 `微博搜索爬虫.app`，首次需右键→打开 |

### 获取 Cookie

1. 打开浏览器登录 [weibo.com](https://weibo.com)
2. 按 `F12` 打开开发者工具
3. 切换到「网络」(Network) 标签
4. 刷新页面，点击左侧的weibo.com
5. 在请求头 (Request Headers) 中找到 `Cookie`，整行复制
<img width="1270" height="758" alt="image" src="https://github.com/user-attachments/assets/bc70ce32-8acb-466f-b3f7-ec03fcd85785" />

6. 粘贴到程序「设置」页的 Cookie 输入框，可点「检测是否有效」确认

### 使用步骤

1. 在「设置」中粘贴 Cookie，按需修改保存位置
2. 点击左下角「新建任务」，填写关键词（每行一个，或从 txt 导入）、日期范围和筛选条件
3. 选择「立即开始」，或「加入队列」后在「队列」页调整顺序再开始
4. 在「进行中」查看进度，在「结果库」检索和导出结果

### 文件位置

| 运行方式 | 结果文件（CSV、图片、视频） | 设置与结果库（settings.json、data.db） |
|------|------|------|
| Windows | exe 所在目录下的 `结果文件/` | exe 所在目录 |
| macOS | `~/Documents/微博搜索爬虫/结果文件/` | `~/Library/Application Support/微博搜索爬虫/` |
| 源码运行 | 项目目录下的 `结果文件/` | 项目目录 |

结果文件位置可在「设置」中修改。每个关键词一个子文件夹，图片和视频分别在其中的 `images/`、`videos/` 下。

## 从源码运行

```bash
# 克隆项目
git clone https://github.com/xLuckww/weibo-search-gui.git
cd weibo-search-gui

# 安装依赖（Python 3.9+）
pip install -r requirements.txt

# 启动 GUI
python gui.py

# 运行测试
python -m unittest discover -s tests -t .
```

### 项目结构

| 路径 | 说明 |
|------|------|
| `weibo/` | 原项目的 Scrapy 爬虫 |
| `weibo_gui/` | 图形界面：任务队列、结果库、爬虫子进程管理等 |
| `weibo_gui/qml/` | 界面（PySide6 + QML） |
| `gui.py` | 程序入口 |
| `tests/` | 单元测试 |

界面每次运行一个关键词时，会以 `--crawl` 参数启动程序自身作为爬虫子进程，进度通过子进程输出中的事件行回传给界面。

## 打包为可执行文件

```bash
pip install pyinstaller

# Windows
python build_exe.py

# macOS
python3 build_mac.py
```

打包完成后在 `dist/` 目录下：Windows 为 `微博搜索爬虫/` 文件夹（分发时整体压缩），macOS 为 `微博搜索爬虫.app`。

推送到 `master` 分支后，GitHub Actions 会运行测试并自动构建 Windows 与 macOS 版本，可在 Actions 页面下载。

## 输出字段

| 字段 | 说明 |
|------|------|
| 微博id | 微博的数字id |
| 微博bid | 微博的bid |
| 用户昵称 | 发布者昵称 |
| 微博正文 | 微博内容 |
| 头条文章url | 头条文章链接 |
| 发布位置 | 位置信息 |
| 艾特用户 | @的用户 |
| 话题 | #话题# |
| 转发数 / 评论数 / 点赞数 | 互动数据 |
| 发布时间 | 发布时间 |
| 发布工具 | 如iPhone客户端等 |
| 微博图片url | 图片链接 |
| 微博视频url | 视频链接 |
| retweet_id | 转发微博的原微博id |
| ip | 发布ip |
| user_authentication | 用户类型：蓝v/黄v/红v/金v/普通用户 |
| 会员类型 / 会员等级 | 微博会员信息 |

## 致谢

本项目基于 [dataabc/weibo-search](https://github.com/dataabc/weibo-search) 开发，感谢原作者的贡献。

## 幕后故事
最开始使用 [dataabc/weibo-search](https://github.com/dataabc/weibo-search)是为了我写小论文的数据提供工具支持，但是每次使用时都要重新去setting文件修改配置，并且在我把文件发给我的同门和室友他们使用时，考虑到他们没有编程基础，并且部署环境什么的比较麻烦，遂二次开发出gui界面并打包成mac和win可以直接使用的软件，方便没有编程基础的人也可以直接使用。
