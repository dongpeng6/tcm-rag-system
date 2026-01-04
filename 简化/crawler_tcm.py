#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
中医古籍专用爬虫系统
专门用于爬取《黄帝内经》《伤寒论》《金匮要略》《温病条辨》等中医经典
"""

import os
import re
import time
import json
import requests
import hashlib
import logging
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Any
from urllib.parse import urljoin, urlparse
from datetime import datetime
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed
import concurrent.futures

from bs4 import BeautifulSoup
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.logging import RichHandler
from rich.panel import Panel
from rich.table import Table
from rich.console import Console

@dataclass
class ChapterInfo:
    """章节信息数据类"""
    title: str
    url: str
    index: int = 0
    content: str = ""
    word_count: int = 0
    char_count: int = 0

class TraditionalMedicineCrawler:
    """中医古籍专用爬虫类"""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Cache-Control': 'max-age=0',
        })

        # 中医网站特定规则
        self.domain_rules = {}

        # 爬取统计
        self.stats = {
            'total_urls': 0,
            'successful_crawls': 0,
            'failed_crawls': 0,
            'skipped_urls': 0,
            'total_chars': 0,
        }

    def setup_domain_rules(self, domain: str):
        """为不同中医网站设置特定规则"""
        rules = {
            'ctext.org': {
                'content_selectors': [
                    'div#content3',
                    'div#content',
                    'div.body',
                    'div.chapter',
                    'div.section',
                    'div.article-content',
                ],
                'remove_selectors': [
                    'div#footer',
                    'div.metadata',
                    'span.note',
                    'div.comment',
                    'div.ads',
                    'div.advertisement',
                    'div.related',
                    'nav',
                    'div.navigation',
                ],
                'encoding': 'utf-8',
                'delay': 1.5,
                'max_retries': 3,
            },
            'zhongyiguji.com': {
                'content_selectors': [
                    'div.main-content',
                    'article',
                    'div.content',
                    'div.article-content',
                    'div.post-content',
                ],
                'remove_selectors': [
                    '.advertisement',
                    '.comment',
                    '.related-posts',
                    '.sidebar',
                    '.widget',
                ],
                'encoding': 'gbk',  # 有些老网站用GBK
                'delay': 2.0,
                'max_retries': 3,
            },
            'guoxue123.com': {
                'content_selectors': [
                    'body > div:last-child',
                    'div.content',
                    'div.article',
                ],
                'remove_selectors': [],
                'encoding': 'utf-8',
                'delay': 1.0,
                'max_retries': 2,
            },
            'guoxue.com': {
                'content_selectors': [
                    'div.content',
                    'div.article-content',
                    'div.text-content',
                ],
                'remove_selectors': [
                    'div.sidebar',
                    'div.comment',
                    'div.related',
                ],
                'encoding': 'utf-8',
                'delay': 1.5,
                'max_retries': 3,
            }
        }

        self.domain_rules = rules.get(domain, {
            'content_selectors': ['div.content', 'article', 'div.body'],
            'remove_selectors': ['div.ads', 'div.comment'],
            'encoding': 'utf-8',
            'delay': 2.0,
            'max_retries': 3,
        })

    def get_book_structure(self, book_url: str) -> List[ChapterInfo]:
        """获取中医书籍的章节结构"""
        logger.info(f"正在获取书籍目录: {book_url}")

        html_content = self.fetch_with_retry(book_url)
        soup = BeautifulSoup(html_content, 'html.parser')

        # 提取章节链接
        chapter_links = self.extract_chapter_links(soup, book_url)

        chapters = []
        for i, (title, url) in enumerate(chapter_links, 1):
            chapters.append(ChapterInfo(
                title=title,
                url=url,
                index=i
            ))

        logger.info(f"找到 {len(chapters)} 个章节")
        return chapters

    def extract_chapter_links(self, soup: BeautifulSoup, base_url: str) -> List[Tuple[str, str]]:
        """从目录页提取章节链接"""
        chapter_links = []

        # 尝试多种目录结构
        directory_selectors = [
            'div#directory a',      # CTEXT常用
            'div.catalog a',        # 目录
            'ul.chapter-list a',    # 章节列表
            'div.chapters a',       # 章节
            'ol li a',              # 有序列表
            'ul li a',              # 无序列表
            'div.content a',        # 内容区链接
            'a[href*="chapter"]',   # 包含chapter的链接
            'a[href*="section"]',   # 包含section的链接
            'a[href*="article"]',   # 包含article的链接
        ]

        for selector in directory_selectors:
            links = soup.select(selector)
            if links:
                for link in links:
                    href = link.get('href')
                    if href:
                        full_url = urljoin(base_url, href)
                        title = link.get_text(strip=True)

                        # 过滤无效链接
                        if self.is_valid_chapter_link(href, title):
                            chapter_links.append((title, full_url))

                if chapter_links:
                    logger.info(f"使用选择器找到 {len(chapter_links)} 个链接: {selector}")
                    break

        # 如果都没找到，尝试查找所有链接
        if not chapter_links:
            all_links = soup.find_all('a', href=True)
            for link in all_links:
                href = link['href']
                title = link.get_text(strip=True)
                if self.is_valid_chapter_link(href, title):
                    full_url = urljoin(base_url, href)
                    chapter_links.append((title, full_url))

        # 去重
        seen = set()
        unique_links = []
        for title, url in chapter_links:
            if url not in seen:
                seen.add(url)
                unique_links.append((title, url))

        return unique_links

    def is_valid_chapter_link(self, href: str, title: str) -> bool:
        """判断是否为有效的章节链接"""
        if not href or not title:
            return False

        # 过滤掉明显不是章节的链接
        invalid_patterns = [
            r'#',                    # 锚点链接
            r'mailto:',              # 邮箱
            r'javascript:',          # JS链接
            r'tel:',                 # 电话
            r'login',                # 登录
            r'register',             # 注册
            r'admin',                # 管理
            r'upload',               # 上传
        ]

        for pattern in invalid_patterns:
            if re.search(pattern, href, re.IGNORECASE):
                return False

        # 检查标题是否包含有意义的内容
        meaningful_keywords = [
            '上经', '下经', '素问', '灵枢', '伤寒', '金匮', '温病',
            '杂病', '脉法', '方剂', '本草', '针灸', '养生', '病机',
            '第一章', '第一节', '第一篇', '卷一', '卷二',
            '第一', '第二', '第三', '第四', '第五',
            '论', '篇', '章', '节', '卷', '部', '集',
        ]

        title_lower = title.lower()
        for keyword in meaningful_keywords:
            if keyword in title_lower:
                return True

        # 如果标题长度大于10且小于100，也认为是有效的
        if 10 < len(title) < 100:
            return True

        return False

    def fetch_chapter_content(self, chapter: ChapterInfo) -> ChapterInfo:
        """爬取单个章节的内容"""
        try:
            logger.info(f"正在爬取章节: {chapter.title}")

            # 获取域名规则
            domain = urlparse(chapter.url).netloc
            self.setup_domain_rules(domain)

            # 获取HTML内容
            html_content = self.fetch_with_retry(chapter.url)

            # 提取正文内容
            content = self.extract_classical_text(
                BeautifulSoup(html_content, 'html.parser'),
                chapter.url
            )

            if content:
                chapter.content = content
                chapter.word_count = len(content.split())
                chapter.char_count = len(content)
                self.stats['successful_crawls'] += 1
                self.stats['total_chars'] += len(content)
                logger.info(f"✅ 爬取成功: {chapter.title} ({len(content)} 字)")
            else:
                logger.warning(f"⚠️  内容为空: {chapter.title}")
                self.stats['skipped_urls'] += 1

            # 礼貌延迟
            time.sleep(self.domain_rules.get('delay', 1.5))

        except Exception as e:
            logger.error(f"❌ 爬取失败: {chapter.title} - {e}")
            self.stats['failed_crawls'] += 1

        return chapter

    def fetch_with_retry(self, url: str, max_retries: Optional[int] = None) -> str:
        """带重试机制的HTTP请求"""
        if max_retries is None:
            max_retries = self.domain_rules.get('max_retries', 3)

        for attempt in range(max_retries):
            try:
                response = self.session.get(
                    url,
                    timeout=30,
                    headers=self.session.headers
                )
                response.raise_for_status()

                # 处理编码
                encoding = self.domain_rules.get('encoding', 'utf-8')
                try:
                    content = response.content.decode(encoding)
                except (UnicodeDecodeError, LookupError):
                    content = response.content.decode('utf-8', errors='ignore')

                self.stats['total_urls'] += 1
                return content

            except requests.RequestException as e:
                if attempt == max_retries - 1:
                    raise e
                logger.warning(f"请求失败，第 {attempt + 1} 次重试: {url}")
                time.sleep(2 ** attempt)  # 指数退避

        raise Exception(f"重试 {max_retries} 次后仍然失败: {url}")

    def extract_classical_text(self, soup: BeautifulSoup, url: str) -> str:
        """提取中医古籍原文的特殊方法"""
        # 中医古籍常有特殊格式：
        # 1. 竖排文字（古代排版）
        # 2. 小字注释
        # 3. 不同版本对照

        # 优先查找古籍原文区域
        classical_selectors = [
            'div.guji-text',     # 古籍文本
            'div.classical-text',
            'pre.classical',
            'div.original',      # 原文
            'div.text-block',
            'div.article-body',
            'div.post-content',
            'div#content',
            'div#content3',
            'article',
            'div.body',
            'div.chapter-content',
            'div.section-content',
            'div.item-content',
            'div.content',
        ]

        # 查找注释区域（可能需要分别提取）
        annotation_selectors = [
            'span.annotation',
            'small.note',
            'div.commentary',
            'div.explanation',
            'div.annotation',
            'div.comment',
            'div.note',
        ]

        # 尝试提取主内容
        main_content = None
        for selector in classical_selectors:
            content = soup.select_one(selector)
            if content:
                # 检查内容长度
                text_content = content.get_text(strip=True)
                if len(text_content) > 50:  # 至少50字
                    main_content = content
                    logger.debug(f"使用选择器: {selector}")
                    break

        # 如果没有找到，尝试查找所有可能的文本容器
        if not main_content:
            potential_containers = [
                soup.select_one('div.content'),
                soup.select_one('article'),
                soup.select_one('div.body'),
                soup.find('body'),
            ]

            for container in potential_containers:
                if container:
                    text_content = container.get_text(strip=True)
                    if len(text_content) > 100:
                        main_content = container
                        break

        if not main_content:
            return ""

        # 清洗HTML
        text = self.clean_html_content(main_content)

        # 移除无关内容
        text = self.remove_unwanted_content(text)

        # 处理古籍特殊格式
        text = self.handle_classical_formatting(text)

        # 规范化文本
        text = self.normalize_classical_text(text)

        return text.strip()

    def clean_html_content(self, element) -> str:
        """清洗HTML内容，保留纯文本"""
        # 移除脚本和样式
        for script in element.find_all(['script', 'style', 'iframe']):
            script.decompose()

        # 移除特定的无关元素
        remove_selectors = self.domain_rules.get('remove_selectors', [])
        for selector in remove_selectors:
            for element_to_remove in element.select(selector):
                element_to_remove.decompose()

        # 提取纯文本
        text = element.get_text(separator='\n', strip=True)
        return text

    def remove_unwanted_content(self, text: str) -> str:
        """移除无关内容"""
        # 移除广告
        ad_patterns = [
            r'【\s*扫码关注\s*】.*?$',
            r'^本文章由.*?整理$',
            r'^上一篇：.*?下一篇：',
            r'^相关推荐：.*?$',
            r'^【广告】.*?$',
            r'^赞助商链接.*?$',
            r'^免责声明.*?$',
            r'^版权说明.*?$',
        ]

        for pattern in ad_patterns:
            text = re.sub(pattern, '', text, flags=re.MULTILINE | re.IGNORECASE)

        # 移除多余的空白行
        lines = text.split('\n')
        cleaned_lines = []
        empty_count = 0

        for line in lines:
            line = line.strip()
            if line:
                cleaned_lines.append(line)
                empty_count = 0
            else:
                empty_count += 1
                if empty_count < 3:  # 最多保留2个空行
                    cleaned_lines.append('')

        return '\n'.join(cleaned_lines)

    def handle_classical_formatting(self, text: str) -> str:
        """处理古籍特殊格式"""
        # 1. 处理竖排转横排的遗留问题
        # 古籍常按字符换行，需要合并
        lines = text.split('\n')
        merged_lines = []
        current_line = ""

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 如果行长度很短（<10字符），可能是竖排换行，尝试合并
            if len(line) < 10 and len(current_line) < 50:
                current_line += line
            else:
                if current_line:
                    merged_lines.append(current_line)
                current_line = line

        if current_line:
            merged_lines.append(current_line)

        text = '\n'.join(merged_lines)

        # 2. 处理注释格式（小字、双行夹注）
        # 格式如：阴^虚火^旺 或 气虚(指元气不足)
        text = re.sub(r'(\w)\^(\w)', r'\1（\2）', text)  # 处理注音
        text = re.sub(r'(\w+)\(([^)]+)\)', r'\1（\2）', text)  # 统一括号

        return text

    def normalize_classical_text(self, text: str) -> str:
        """规范化古籍文本"""
        # 规范化标点（古籍常混用）
        punctuation_map = {
            '，': ',', '。': '.', '；': ';', '：': ':',
            '？': '?', '！': '!', '「': '"', '」': '"',
            '『': '"', '』': '"', '《': '"', '》': '"',
            '、': ',',
        }

        for old, new in punctuation_map.items():
            text = text.replace(old, new)

        # 统一引号
        text = re.sub(r'“([^”]*)”', r'"\1"', text)
        text = re.sub(r'‘([^’]*)’', r"'\1'", text)

        return text

# 全局变量
console = Console()
logger = logging.getLogger("crawler_tcm")

def setup_logging():
    """设置日志系统"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[
            RichHandler(
                rich_tracebacks=True,
                show_time=True,
                show_path=True,
            )
        ]
    )

if __name__ == "__main__":
    setup_logging()
    logger.info("中医古籍爬虫系统启动")