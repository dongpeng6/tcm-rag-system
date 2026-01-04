import requests
from bs4 import BeautifulSoup
from markdownify import markdownify as md
import os

# 目标：爬取 FastAPI 的一部分文档作为示例
URLS = [
    "https://fastapi.tiangolo.com/zh/",  # 首页
    "https://fastapi.tiangolo.com/zh/tutorial/first-steps/", # 第一步
    "https://fastapi.tiangolo.com/zh/tutorial/path-params/", # 路径参数
]

DATA_DIR = "./data"
if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

def crawl_and_save(url):
    try:
        print(f"正在爬取: {url}")
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        
        # 1. 解析 HTML
        soup = BeautifulSoup(response.content, "html.parser")
        
        # 2. 数据清洗 (关键步骤！)
        # 去掉导航栏、页脚、脚本等无用噪音，只保留正文
        # 注意：不同网站的 article 标签或 id 不同，需要按 F12 观察
        content_div = soup.find("article") or soup.find("main") or soup.body
        
        if not content_div:
            print(f"警告: 未找到正文内容 {url}")
            return

        # 3. 将 HTML 转换为 Markdown
        # heading_style="ATX" 意味着使用 # 标题，而不是下划线
        markdown_text = md(str(content_div), heading_style="ATX")
        
        # 4. 进一步清洗（可选，正则去除多余换行等）
        # 这里简单处理，你可以根据实际效果加正则
        clean_text = markdown_text.strip()
        
        # 5. 保存文件
        filename = url.split("/")[-2] + ".md" # 简单的文件名生成逻辑
        filepath = os.path.join(DATA_DIR, filename)
        
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"Source: {url}\n\n") # 在开头保留来源URL，方便溯源
            f.write(clean_text)
            
        print(f"已保存: {filepath}")

    except Exception as e:
        print(f"爬取失败 {url}: {e}")

if __name__ == "__main__":
    for url in URLS:
        crawl_and_save(url)