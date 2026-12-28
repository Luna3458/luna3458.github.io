# Connectigo 个人站

https://luna3458.github.io/

网站使用已确认的深蓝科技风设计和 Connectigo Logo。历史发布通过 `archives.json` 保存公开内容；新的 Markdown 教程来自 Luna3458/Connectigo-VPN 的 main 分支。

## 自动同步

- GitHub Actions 每小时在 17 分和 47 分检查主仓库，可在工作流页面使用 Run workflow 立即同步。
- 构建检查上一次站点清单，内容没有变化时自动跳过部署。
- 新文章自动加入首页、搜索、分类及独立阅读页。主仓库教程的规范 URL 继续指向既有 Connectigo-VPN Pages。
- 根站 sitemap 包含独立规范页面。根域名 robots.txt 同时声明两个站点地图。成功部署后仅向 IndexNow 通知有变化的根站规范网址。

## 本地构建

```sh
python3 -m pip install mistune==3.2.0
git clone --branch main https://github.com/Luna3458/Connectigo-VPN.git guides
python3 build_site.py --repo guides
```

构建产物在 dist，不要求手工编辑。保持现有文章路径和 GitHub 源链接。
