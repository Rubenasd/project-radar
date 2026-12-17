# 项目雷达 Project Radar

面向中文内容创作者的开源项目选题发现工具。自动收集 GitHub 新项目与 Star 增长，并关联 Hacker News 讨论线索，帮助发现值得制作短视频的实用软件与 AI 工具。

## 功能
- GitHub 项目发现（按最近更新与 Star 数筛选）
- Star 采集快照：逐次采集后计算 24 小时和 7 天增长
- Hacker News 讨论线索
- 机会评分、关键词搜索、分类筛选与收藏
- 视频选题角度和口播脚本初稿
- GitHub Actions 每日自动采集并部署 GitHub Pages

## 本地预览
直接用浏览器打开 `index.html`。首次打开若浏览器限制本地 JSON 读取，可运行：
`python -m http.server 8000`，然后访问 http://localhost:8000。

## 自动部署
仓库 Settings → Pages → Build and deployment → Source 选择 **GitHub Actions**。
工作流会每日采集并部署到 Pages。首次运行后稍等片刻访问：
https://rubenasd.github.io/project-radar/

## 数据说明
首次采集建立 Star 基线；至少间隔一次采集后才有 24 小时增长，积累满 7 天后才有 7 天增长。Hacker News 数据代表社区讨论线索，不等于中文短视频平台的覆盖量。抖音、视频号、好看视频的中文内容稀缺程度需要人工核验，不会伪造视频数量。

## 免责声明
项目数据来自 GitHub Search API 与 Hacker News Algolia API；受 API 限流、网络可用性和采集时间影响。评分仅用于辅助选题，不构成项目质量或商业价值保证。
