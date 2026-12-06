import json
import os
import re
import urllib.request
import urllib.error
from datetime import datetime, timezone

DATA_FILE = "projects.json"
README_FILE = "README.md"
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")

def github_api_get(url):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "x-opensource-vault-updater"
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print(f"[WARN] HTTP {e.code} for {url}")
        return None
    except Exception as e:
        print(f"[WARN] Error fetching {url}: {e}")
        return None

def parse_github_repo(url):
    if not url or not isinstance(url, str):
        return None
    match = re.match(r"https?://github\.com/([^/]+)/([^/#?]+)", url.strip())
    if match:
        owner, repo = match.group(1), match.group(2)
        if repo.endswith(".git"):
            repo = repo[:-4]
        return owner, repo
    return None

def update_projects():
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        projects = json.load(f)

    for p in projects:
        parsed = parse_github_repo(p.get("repo_url", ""))
        if not parsed:
            continue

        owner, repo = parsed
        repo_data = github_api_get(f"https://api.github.com/repos/{owner}/{repo}")
        if repo_data:
            p["stars_snapshot"] = repo_data.get("stargazers_count", p.get("stars_snapshot"))
            if repo_data.get("pushed_at"):
                p["last_pushed"] = repo_data["pushed_at"][:10]
            p["archived"] = repo_data.get("archived", False)

        dl = p.get("download_url", "")
        if not dl or ("github.com" in dl and "/releases" in dl):
            rel_data = github_api_get(f"https://api.github.com/repos/{owner}/{repo}/releases/latest")
            if rel_data and rel_data.get("html_url"):
                p["download_url"] = rel_data["html_url"]

    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(projects, f, ensure_ascii=False, indent=2)

    generate_readme(projects)

def generate_readme(projects):
    categories = {}
    for p in projects:
        cat = p.get("category", "未分类")
        categories.setdefault(cat, []).append(p)

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# X 平台开源项目收藏库",
        "",
        f"> 共收录 **{len(projects)}** 个项目 ｜ 最后自动更新：`{now_str}`",
        "> 推荐使用本仓库的 **GitHub Pages 网页版** 进行多关键词实时搜索与评分筛选。",
        ""
    ]

    for cat, items in categories.items():
        lines.append(f"## {cat} ({len(items)})")
        lines.append("")
        lines.append("| 项目 | 评分 | Stars | 简介 | 链接 |")
        lines.append("| :--- | :---: | :---: | :--- | :--- |")
        for p in sorted(items, key=lambda x: x.get("rating") or 0, reverse=True):
            name = p["name"]
            rating = f"⭐ {p.get('rating', '-')}"
            stars = f"{p['stars_snapshot']:,}" if isinstance(p.get("stars_snapshot"), int) else "-"
            summary = p.get("summary", "").replace("|", "\\|")
            links = []
            if p.get("repo_url", "").startswith("http"):
                links.append(f"[仓库]({p['repo_url']})")
            if p.get("x_source", "").startswith("http"):
                links.append(f"[X原帖]({p['x_source']})")
            lines.append(f"| **{name}** | {rating} | {stars} | {summary} | {' / '.join(links)} |")
        lines.append("")

    with open(README_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

if __name__ == "__main__":
    update_projects()
