import json
import os
import time
import random
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

class TCMCrawler:
    def __init__(self, config_path='books_config.json'):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        self.settings = self.config['settings']
        if not os.path.exists(self.settings['output_dir']):
            os.makedirs(self.settings['output_dir'])

    def get_random_headers(self):
        ua_list = self.settings.get('user_agent_list', [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        ])
        return {
            "User-Agent": random.choice(ua_list),
            "Referer": "https://ctext.org/",
            "Connection": "close"
        }

    def get_soup(self, url):
        for i in range(5):
            try:
                with requests.Session() as session:
                    retries = Retry(total=3, backoff_factor=1, status_forcelist=[500, 502, 503, 504])
                    session.mount('https://', HTTPAdapter(max_retries=retries))
                    response = session.get(url, headers=self.get_random_headers(), timeout=30)
                    
                    if response.status_code == 200:
                        response.encoding = 'utf-8'
                        return BeautifulSoup(response.text, 'html.parser')
                    elif response.status_code == 403:
                        print(f"⚠️ 403 Forbidden，休息 20 秒...")
                        time.sleep(20)
            except Exception as e:
                if "10054" in str(e):
                    print(f"🔄 连接重置，正在重试...")
                    time.sleep(5)
                else:
                    print(f"⚠️ 错误: {e}")
            time.sleep(random.uniform(2, 4))
        return None

    def extract_content_universal(self, soup):
        """
        V8 全能提取：自动识别 正式版(Table) 和 Wiki版(Div)
        """
        # 1. 尝试正式版结构 (content3 + td.ctext)
        content_div = soup.find('div', id='content3')
        if content_div and content_div.find('td', class_='ctext'):
            # 这是像伤寒论那样的正式页面
            texts = []
            for cell in content_div.find_all('td'):
                classes = cell.get('class', [])
                if 'ctext' in classes and 'opt' not in classes:
                    for junk in cell.find_all(['div', 'a', 'script', 'span']):
                        junk.decompose()
                    t = cell.get_text(separator='\n').strip()
                    if t: texts.append(t)
            return "\n".join(texts)

        # 2. 尝试 Wiki 版结构 (content + div/text)
        # 针对你截图中的神农本草经页面
        content_main = soup.find('div', id='content')
        if content_main:
            # Wiki 页面通常包含很多杂质，需要精准清洗
            
            # 移除 Wiki 特有的行号链接 (那个 [>>] 图标)
            # 它们通常在 class='etext' 或带有 href 的 a 标签里
            for a in content_main.find_all('a'):
                # 移除包含行号跳转的链接
                if a.get_text() == ">>" or "wiki.pl" in a.get('href', ''):
                    a.decompose()
            
            # 移除顶部的功能区
            for junk in content_main.find_all('div', id=['opt_hdr', 'footer']):
                junk.decompose()
            
            # 移除 Wiki 的导航表格
            for tbl in content_main.find_all('table'):
                # 如果表格里有 "维基" 字样，通常是面包屑导航，删掉
                if "维基" in tbl.get_text():
                    tbl.decompose()

            # 提取剩余文本
            # Wiki 的文本可能在 p 标签，也可能直接是 div
            raw_text = content_main.get_text(separator='\n')
            
            # 二次清洗：去除空行和行首的数字编号 (如 "1  上药...")
            clean_lines = []
            for line in raw_text.split('\n'):
                line = line.strip()
                if not line: continue
                # 去除 "相关资料", "字典" 等侧边栏残留
                if line in ["相关资料", "字典", "讨论区", "图书馆", "维基"]: continue
                # 简单的行号清洗 (可选)
                clean_lines.append(line)
            
            return "\n".join(clean_lines)

        return ""

    def parse_catalog(self, book_data):
        print(f"\n📘 解析目录: {book_data['title']} ...")
        soup = self.get_soup(book_data['url'])
        if not soup: return []

        chapters = []
        links = soup.find_all('a', href=True)
        
        for link in links:
            href = link['href']
            text = link.get_text().strip()
            
            # Keyword 匹配逻辑
            if book_data['keyword'] not in href:
                continue

            # Wiki 页面特有的过滤：不要抓取 "修改", "查看历史" 这种链接
            if "action=" in href: continue

            full_url = urljoin(self.settings['base_url'], href)
            
            # 去重
            if not any(c['url'] == full_url for c in chapters):
                # 只有标题不是纯数字或符号时才添加
                if len(text) > 1:
                    chapters.append({'title': text, 'url': full_url})
        
        if len(chapters) == 0:
            print(f"❌ 未找到章节。请确认 Config 中的 URL 是目录页而非正文页。")
        else:
            print(f"✅ 找到 {len(chapters)} 章")
            
        return chapters

    def crawl_chapter(self, book_title, chapter, index, total):
        book_dir = os.path.join(self.settings['output_dir'], book_title)
        if not os.path.exists(book_dir): os.makedirs(book_dir)

        safe_title = chapter['title'].replace('/', '_').replace('\\', '_').strip()
        filename = os.path.join(book_dir, f"{str(index+1).zfill(3)}_{safe_title}.txt")

        if os.path.exists(filename) and os.path.getsize(filename) > 200:
            print(f"  [已存在] {chapter['title']}")
            return

        print(f"  ⬇️ [{index+1}/{total}] {chapter['title']}")
        soup = self.get_soup(chapter['url'])
        
        if soup:
            # 使用 V8 全能提取
            content = self.extract_content_universal(soup)
            
            if len(content) > 50: # Wiki 页面通常字数较多
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(f"TITLE: {chapter['title']}\n")
                    f.write(f"URL: {chapter['url']}\n")
                    f.write("-" * 20 + "\n")
                    f.write(content)
            else:
                 print(f"  ⚠️ 内容过短 ({len(content)}字)，可能抓取失败")
            
            time.sleep(random.uniform(*self.settings['delay_range']))
        else:
            print(f"  ❌ 网络请求失败")

    def run(self):
        for book in self.config['books']:
            try:
                chapters = self.parse_catalog(book)
                for i, chapter in enumerate(chapters):
                    self.crawl_chapter(book['title'], chapter, i, len(chapters))
            except Exception as e:
                print(f"❌ 严重错误: {e}")

if __name__ == "__main__":
    crawler = TCMCrawler()
    crawler.run()

# import json
# import os
# import time
# import random
# import requests
# from bs4 import BeautifulSoup
# from urllib.parse import urljoin

# class TCMCrawler:
#     def __init__(self, config_path='books_config.json'):
#         with open(config_path, 'r', encoding='utf-8') as f:
#             self.config = json.load(f)
        
#         self.settings = self.config['settings']
#         self.headers = {
#             "User-Agent": self.settings['user_agent'],
#             "Referer": "https://ctext.org/"
#         }
        
#         if not os.path.exists(self.settings['output_dir']):
#             os.makedirs(self.settings['output_dir'])

#     def get_soup(self, url):
#         # 减少重试次数，避免在对方服务器敏感时还要硬闯
#         for i in range(3): 
#             try:
#                 with requests.Session() as session:
#                     # 减少底层重试
#                     retries = Retry(total=2, backoff_factor=2, status_forcelist=[500, 502, 503, 504])
#                     session.mount('https://', HTTPAdapter(max_retries=retries))
                    
#                     response = session.get(url, headers=self.get_random_headers(), timeout=30)
                    
#                     if response.status_code == 200:
#                         response.encoding = 'utf-8'
#                         # 如果成功了，为了保险，额外再多睡 2 秒
#                         time.sleep(2)
#                         return BeautifulSoup(response.text, 'html.parser')
#                     elif response.status_code == 403:
#                         print(f"⚠️ 403 Forbidden - IP 可能又被封了，强制停止！")
#                         # 遇到 403 直接退出程序，保护 IP
#                         os._exit(0) 
#             except Exception as e:
#                 print(f"⚠️ 错误: {e}")
            
#             # 失败后等待时间加长
#             time.sleep(10)
#         return None

#     def extract_content_precise(self, soup):
#         """
#         V5 策略：基于用户发现的 #content3 进行精准提取
#         """
#         # 1. 定位核心容器 content3
#         content_div = soup.find('div', id='content3')
        
#         # 如果有些页面没有 content3 (比如目录页误入)，尝试回退到 content
#         if not content_div:
#             content_div = soup.find('div', id='content')

#         if not content_div:
#             return ""

#         extracted_texts = []

#         # 2. 遍历容器内的所有表格行
#         # ctext 的结构是：一行原文，一行翻译/注释(如果有)
#         # 我们只关心原文，原文通常在 class="ctext" 的 td 中
        
#         # 查找所有 td 标签
#         cells = content_div.find_all('td')
        
#         for cell in cells:
#             # 获取 class 列表
#             classes = cell.get('class', [])
            
#             # 3. 核心筛选逻辑 (根据你的截图定制)
#             # 条件A: 必须包含 'ctext' 类
#             if 'ctext' in classes:
#                 # 条件B: 不能包含 'opt' 类 (截图里的 "辨少阴病..." 是 class="ctext opt"，那是导航，不是正文)
#                 if 'opt' in classes:
#                     continue
                
#                 # 4. 清理单元格内部的杂质
#                 # 截图显示文字旁边有 <div id="comm282461"> (评论图标) -> 删除
#                 # 还有可能有的 <a href="..."> (字典链接) -> 删除
#                 for junk in cell.find_all(['div', 'a', 'script', 'span']):
#                     junk.decompose()
                
#                 # 5. 提取纯净文本
#                 text = cell.get_text(separator='\n').strip()
#                 if text:
#                     extracted_texts.append(text)

#         # 将所有片段合并
#         return "\n".join(extracted_texts)

#     def parse_catalog(self, book_data):
#         print(f"\n📘 解析目录: {book_data['title']} ...")
#         soup = self.get_soup(book_data['url'])
#         if not soup: return []

#         chapters = []
#         # 在 content3 模式下，目录页可能在 content3 里，也可能在 content 里
#         # 我们先找链接
#         links = soup.find_all('a', href=True)
#         for link in links:
#             href = link['href']
#             text = link.get_text().strip()
            
#             # 过滤逻辑
#             if book_data['keyword'] in href and text:
#                 if any(x in href for x in ['discussion', 'library', 'ens', 'wiki', 'dictionary']):
#                     continue
#                 if all(ord(c) < 128 for c in text): # 排除纯英文标题
#                     continue
                    
#                 full_url = urljoin(self.settings['base_url'], href)
#                 if not any(c['url'] == full_url for c in chapters):
#                     chapters.append({'title': text, 'url': full_url})
        
#         print(f"✅ 找到 {len(chapters)} 章")
#         return chapters

#     def crawl_chapter(self, book_title, chapter, index, total):
#         book_dir = os.path.join(self.settings['output_dir'], book_title)
#         if not os.path.exists(book_dir): os.makedirs(book_dir)

#         safe_title = chapter['title'].replace('/', '_').strip()
#         filename = os.path.join(book_dir, f"{str(index+1).zfill(3)}_{safe_title}.txt")

#         # 只要文件存在且有内容，就跳过
#         if os.path.exists(filename) and os.path.getsize(filename) > 100:
#             print(f"  [跳过] {chapter['title']}")
#             return

#         print(f"  ⬇️ [{index+1}/{total}] {chapter['title']}")
#         soup = self.get_soup(chapter['url'])
        
#         if soup:
#             # 使用 V5 精准提取
#             content = self.extract_content_precise(soup)
            
#             if len(content) < 10:
#                 print(f"  ⚠️ 警告: 抓取内容过少，可能目标结构有变")
            
#             with open(filename, 'w', encoding='utf-8') as f:
#                 f.write(f"TITLE: {chapter['title']}\n")
#                 f.write(f"URL: {chapter['url']}\n")
#                 f.write("-" * 20 + "\n")
#                 f.write(content)
            
#             time.sleep(random.uniform(*self.settings['delay_range']))
#         else:
#             print(f"  ❌ 网络请求失败")

#     def run(self):
#         for book in self.config['books']:
#             chapters = self.parse_catalog(book)
#             for i, chapter in enumerate(chapters):
#                 self.crawl_chapter(book['title'], chapter, i, len(chapters))

# if __name__ == "__main__":
#     crawler = TCMCrawler()
#     crawler.run()