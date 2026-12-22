# AI 羊毛研究所

本目录是 Project Radar 仓库内的独立 AI 免费资源导航子站，不覆盖原有项目雷达与资源日报。

## 页面
GitHub Pages 发布后访问：`https://rubenasd.github.io/project-radar/ai-wool-lab/`

## 更新机制
仓库现有 GitHub Actions 工作流会每日运行 `scripts/collect.py`，并运行本目录的 `ai-wool-lab/scripts/collect.py`。后者仅采集 Google AI Developers、Cloudflare、Hugging Face 公开 RSS 中可能相关的文章，写入 `data/discoveries.json` 作为待审核线索，不会自动认证免费额度。

## 编辑资源
编辑 `data/resources.json`。请核对官方入口、免费层、地区资格、速率限制、商业用途与有效期后，再把状态改成“可申请”。初始条目多数标记为“需核实”。

## 本地预览
在仓库根目录运行 `python -m http.server 8000`，打开 `http://localhost:8000/ai-wool-lab/`。

不要将 API Key、密码或个人 Token 提交到仓库。