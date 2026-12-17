# 项目雷达 Project Radar 2.0

面向中文内容创作者的开源项目选题发现工具，重点寻找可实测、可录屏讲解的实用软件与 AI 工具。

## 2.0 更新
- 新增冷门工具筛选池：近期活跃、Star 20–3,000 的候选项目。
- 扩展 GitHub 搜索维度：新建项目、近期更新、工具类与 AI/LLM 类。
- 保留 Hacker News 讨论线索、Star 快照、24 小时/7 天增长计算。
- 项目卡片增加冷门候选标记；增加冷门宝藏筛选入口。
- 选题详情增加发现来源、实测提醒和真人配音脚本初稿。
- 展示精选目录入口：HelloGitHub、awesome-selfhosted、awesome-curated、awesome-tools。

## 数据来源与边界
自动采集：GitHub Search API、Hacker News Algolia API。精选目录目前作为人工拓展入口，不会把目录仓库本身误当作软件项目，也不会声称已经自动抓取其全部内容。
首次采集建立 Star 基线；至少间隔一次采集后才有 24 小时增长，积累满 7 天后才有 7 天增长。Hacker News 命中只代表搜索讨论线索，不保证讨论与该项目完全相关。
抖音、视频号、好看视频的中文内容稀缺程度、工具实际可用性、价格与系统支持均需发布前人工核验。

## 本地预览
`python -m http.server 8000`，然后访问 http://localhost:8000。

## 自动部署
Settings → Pages → Build and deployment → Source 选择 **GitHub Actions**。
网站：https://rubenasd.github.io/project-radar/

## 免责声明
项目发现与评分仅用于辅助选题，不构成质量、安全或商业价值保证。请检查项目许可证、隐私政策、安装来源及安全性后再使用。
