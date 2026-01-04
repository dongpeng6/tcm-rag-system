#!/usr/bin/env python
# -*- coding: utf-8 -*-

import sys
import io

# 设置标准输出编码（可选，但建议）
if sys.stdout.encoding != 'UTF-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
if sys.stderr.encoding != 'UTF-8':
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify as md
import os
import re
import logging
from urllib.parse import urlparse
from pathlib import Path
import hashlib
from datetime import datetime

# ==================== 配置部分 ====================
URLS = [
    "https://fastapi.tiangolo.com/zh/",
    "https://fastapi.tiangolo.com/zh/tutorial/first-steps/",
    "https://fastapi.tiangolo.com/zh/tutorial/path-params/",
]

DATA_DIR = "./data/raw"  # 原始数据目录
CLEANED_DIR = "./data/cleaned"  # 清洗后数据目录
LOG_DIR = "./logs"

# 创建目录
for dir_path in [DATA_DIR, CLEANED_DIR, LOG_DIR]:
    Path(dir_path).mkdir(parents=True, exist_ok=True)

# 修改日志配置，使用ASCII字符
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f"{LOG_DIR}/crawler_{datetime.now().strftime('%Y%m%d')}.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ==================== 清洗规则定义 ====================
class CleaningRules:
    """定义清洗规则"""
    
    # 1. 要删除的HTML标签和类
    UNWANTED_TAGS = ['script', 'style', 'nav', 'footer', 'aside', 'header']
    UNWANTED_CLASSES = [
        'navbar', 'menu', 'sidebar', 'toc', 'advertisement',
        'notification', 'breadcrumb', 'pagination'
    ]
    
    # 2. FastAPI特定元素（通过观察网站确定）
    FASTAPI_SPECIFIC = ['edit_on_github', 'breadcrumbs', 'switcher']
    
    # 3. 正则表达式模式
    PATTERNS = {
        'multiple_newlines': re.compile(r'\n{3,}'),  # 三个以上换行
        'multiple_spaces': re.compile(r' {2,}'),      # 两个以上空格
        'trailing_spaces': re.compile(r' +$', re.MULTILINE),  # 行尾空格
        'empty_list_items': re.compile(r'^\s*[-*]\s*$', re.MULTILINE),  # 空列表项
        'chinese_spaces': re.compile(r'([\u4e00-\u9fff])\s+([\u4e00-\u9fff])'),  # 中文字符间空格
    }
    
    # 4. 保留的有用标签和属性
    USEFUL_TAGS = ['a', 'img', 'code', 'pre', 'table']
    USEFUL_ATTRS = ['href', 'src', 'alt', 'title']

# ==================== 清洗策略类 ====================
class DataCleaner:
    """数据清洗器"""
    
    def __init__(self, rules=None):
        self.rules = rules or CleaningRules()
        self.cleaning_log = []
        
    def log_step(self, step, description, count=None):
        """记录清洗步骤"""
        log_entry = {
            'step': step,
            'description': description,
            'count': count,
            'timestamp': datetime.now().isoformat()
        }
        self.cleaning_log.append(log_entry)
        logger.info(f"{step}: {description}" + (f" ({count} items)" if count else ""))
    
    def clean_html_structure(self, soup, url):
        """策略一：HTML结构清洗"""
        original_element_count = len(soup.find_all())
        
        # 1.1 删除不需要的标签
        for tag in self.rules.UNWANTED_TAGS:
            for element in soup.find_all(tag):
                element.decompose()
        
        # 1.2 删除特定class的元素
        for class_name in self.rules.UNWANTED_CLASSES + self.rules.FASTAPI_SPECIFIC:
            for element in soup.select(f'.{class_name}'):
                element.decompose()
        
        # 1.3 删除空标签
        empty_tags = soup.find_all(lambda tag: tag.get_text(strip=True) == "" and not tag.find_all())
        for tag in empty_tags:
            tag.decompose()
        
        removed_count = original_element_count - len(soup.find_all())
        self.log_step("HTML_CLEANING", f"Removed {removed_count} unwanted elements")
        
        return soup
    
    def extract_main_content(self, soup, url):
        """策略二：提取主要内容"""
        # 多种选择器策略，按优先级尝试
        selectors = [
            "article",  # 标准文章标签
            "main",     # 主要内容区域
            ".content", # 常见内容类
            "#content", # 常见内容ID
            "div.markdown",  # FastAPI特定
            "div[role='main']",  # ARIA角色
        ]
        
        main_content = None
        selector_used = None
        
        for selector in selectors:
            content = soup.select_one(selector)
            if content and len(content.get_text(strip=True)) > 100:  # 确保有足够内容
                main_content = content
                selector_used = selector
                break
        
        # 如果找不到，使用备用策略：找文本最多的div
        if not main_content:
            all_divs = soup.find_all('div')
            if all_divs:
                main_content = max(all_divs, key=lambda d: len(d.get_text(strip=True)))
                selector_used = "fallback(longest_div)"
        
        self.log_step(
            "CONTENT_EXTRACTION", 
            f"Used selector: {selector_used}", 
            len(main_content.get_text()) if main_content else 0
        )
        
        return main_content
    
    def clean_markdown_text(self, markdown_text, url):
        """策略三：Markdown文本清洗"""
        original_length = len(markdown_text)
        
        # 3.1 应用正则清洗
        cleaned_text = markdown_text
        
        # 移除多余换行
        cleaned_text = self.rules.PATTERNS['multiple_newlines'].sub('\n\n', cleaned_text)
        
        # 移除多余空格
        cleaned_text = self.rules.PATTERNS['multiple_spaces'].sub(' ', cleaned_text)
        cleaned_text = self.rules.PATTERNS['trailing_spaces'].sub('', cleaned_text)
        
        # 修复中文文本（移除中文字符间的空格）
        cleaned_text = self.rules.PATTERNS['chinese_spaces'].sub(r'\1\2', cleaned_text)
        
        # 移除空列表项
        cleaned_text = self.rules.PATTERNS['empty_list_items'].sub('', cleaned_text)
        
        # 3.2 特定URL的清洗规则
        if "first-steps" in url:
            # 移除特定页面的介绍性文字
            cleaned_text = re.sub(r'^#.*入门.*\n+', '', cleaned_text, flags=re.MULTILINE)
        
        # 3.3 标准化标题层级
        lines = cleaned_text.split('\n')
        cleaned_lines = []
        for line in lines:
            if line.startswith('#'):
                # 确保标题后面有空格
                line = re.sub(r'^(#+)([^#\s])', r'\1 \2', line)
            cleaned_lines.append(line)
        
        cleaned_text = '\n'.join(cleaned_lines)
        
        removed_chars = original_length - len(cleaned_text)
        self.log_step("MARKDOWN_CLEANING", f"Removed {removed_chars} excess characters")
        
        return cleaned_text.strip()
    
    def add_metadata(self, content, url, soup):
        """添加元数据"""
        metadata = {
            'source_url': url,
            'domain': urlparse(url).netloc,
            'crawl_date': datetime.now().isoformat(),
            'title': soup.title.string if soup.title else '',
            'content_hash': hashlib.md5(content.encode()).hexdigest()[:16],
            'cleaning_steps': self.cleaning_log,
            'word_count': len(content.split()),
            'char_count': len(content),
        }
        
        metadata_str = '\n'.join([f"<!-- {k}: {v} -->" for k, v in metadata.items()])
        
        return f"{metadata_str}\n\n{content}"
    
    def validate_quality(self, content, min_length=100):
        """质量验证"""
        issues = []
        
        # 检查最小长度
        if len(content) < min_length:
            issues.append(f"Content too short: {len(content)} chars")
        
        # 检查是否包含关键信息
        if 'FastAPI' not in content and 'fastapi' not in content.lower():
            issues.append("May not contain FastAPI content")
        
        # 检查链接完整性
        broken_links = re.findall(r'\]\(\s*(?!http)', content)
        if broken_links:
            issues.append(f"Found {len(broken_links)} potentially broken links")
        
        if issues:
            self.log_step("QUALITY_CHECK", f"Found issues: {', '.join(issues)}", len(issues))
        else:
            self.log_step("QUALITY_CHECK", "Quality check passed", 0)
        
        return len(issues) == 0, issues
    
    def full_clean_pipeline(self, html_content, url):
        """完整的清洗管道"""
        self.cleaning_log = []

        try:
            # 指定编码为UTF-8
            soup = BeautifulSoup(html_content, 'html.parser', from_encoding='utf-8')
            self.log_step("INITIAL", f"Processing {url}", len(html_content))

            # 步骤2: HTML结构清洗
            soup = self.clean_html_structure(soup, url)

            # 步骤3: 提取主要内容
            main_content = self.extract_main_content(soup, url)
            if not main_content:
                raise ValueError("Could not extract main content")

            # 步骤4: 转换为Markdown
            markdown_text = md(
                str(main_content),
                heading_style="ATX",
                strip=['a'],  # 保留链接
                autolinks=False
            )

            # 步骤5: Markdown文本清洗
            cleaned_md = self.clean_markdown_text(markdown_text, url)

            # 步骤6: 添加元数据
            final_content = self.add_metadata(cleaned_md, url, soup)

            # 步骤7: 质量验证
            is_valid, issues = self.validate_quality(final_content)

            # 生成质量报告
            quality_report = {
                'url': url,
                'timestamp': datetime.now().isoformat(),
                'is_valid': is_valid,
                'issues': issues,
                'cleaning_steps': self.cleaning_log,
                'final_stats': {
                    'characters': len(final_content),
                    'words': len(final_content.split()),
                    'lines': final_content.count('\n') + 1
                }
            }

            return final_content, quality_report

        except Exception as e:
            logger.error(f"[ERROR] Cleaning pipeline failed for {url}: {str(e)}")
            raise

# ==================== 爬取器类 ====================
class SmartCrawler:
    """智能爬取器"""
    
    def __init__(self, cleaner=None):
        self.cleaner = cleaner or DataCleaner()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        
    def fetch_with_retry(self, url, max_retries=3):
        """带重试的获取"""
        for attempt in range(max_retries):
            try:
                response = self.session.get(url, timeout=10)
                response.raise_for_status()

                # 明确指定UTF-8编码
                response.encoding = 'utf-8'

                content_type = response.headers.get('content-type', '')
                if 'text/html' not in content_type:
                    logger.warning(f"Non-HTML content from {url}: {content_type}")

                return response.text

            except requests.RequestException as e:
                if attempt == max_retries - 1:
                    raise
                wait_time = 2 ** attempt  # 指数退避
                logger.warning(f"[WARN] Attempt {attempt + 1} failed for {url}: {e}. Retrying in {wait_time}s...")
                import time
                time.sleep(wait_time)
    
    def save_raw_data(self, html_content, url):
        """保存原始数据"""
        filename = f"raw_{hashlib.md5(url.encode()).hexdigest()[:10]}.html"
        filepath = Path(DATA_DIR) / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"<!-- Source: {url} -->\n")
            f.write(f"<!-- Crawled: {datetime.now().isoformat()} -->\n")
            f.write(html_content)
        
        return filepath
    
    def save_cleaned_data(self, cleaned_content, quality_report, url):
        """保存清洗后的数据"""
        # 使用URL路径作为文件名，但做安全处理
        parsed_url = urlparse(url)
        path_parts = [p for p in parsed_url.path.split('/') if p]
        filename = '_'.join(path_parts[-2:]) or 'index'
        filename = re.sub(r'[^\w\-_]', '_', filename)
        
        # 确保文件名合理长度
        if len(filename) > 100:
            filename = filename[:50] + '_' + hashlib.md5(url.encode()).hexdigest()[:8]
        
        filepath = Path(CLEANED_DIR) / f"{filename}.md"
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(cleaned_content)
        
        # 保存质量报告
        report_path = Path(CLEANED_DIR) / f"{filename}_quality.json"
        import json
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(quality_report, f, ensure_ascii=False, indent=2)
        
        return filepath, report_path
    
    def crawl_and_clean(self, url):
        """完整的爬取和清洗流程"""
        logger.info(f"[START] Starting crawl: {url}")
        
        try:
            # 1. 获取原始HTML
            html_content = self.fetch_with_retry(url)
            logger.info(f"[OK] Fetched {len(html_content)} characters from {url}")
            
            # 2. 保存原始数据（用于审计和回滚）
            raw_file = self.save_raw_data(html_content, url)
            logger.info(f"[SAVED] Saved raw data to: {raw_file}")
            
            # 3. 执行清洗管道
            cleaned_content, quality_report = self.cleaner.full_clean_pipeline(html_content, url)
            
            # 4. 保存清洗后的数据和质量报告
            cleaned_file, report_file = self.save_cleaned_data(cleaned_content, quality_report, url)
            
            logger.info(f"[SAVED] Cleaned data saved to: {cleaned_file}")
            logger.info(f"[REPORT] Quality report saved to: {report_file}")
            
            return {
                'url': url,
                'raw_file': str(raw_file),
                'cleaned_file': str(cleaned_file),
                'quality_report': str(report_file),
                'is_valid': quality_report['is_valid'],
                'issues': quality_report['issues']
            }
            
        except Exception as e:
            logger.error(f"[ERROR] Failed to process {url}: {str(e)}")
            return {
                'url': url,
                'error': str(e),
                'success': False
            }

# ==================== 批量处理器 ====================
class BatchProcessor:
    """批量处理管理器"""
    
    def __init__(self, crawler=None):
        self.crawler = crawler or SmartCrawler()
        self.results = []
        
    def process_urls(self, urls, max_concurrent=2):
        """处理URL列表"""
        import concurrent.futures
        
        logger.info(f"[PROCESSING] Processing {len(urls)} URLs")
        
        # 使用线程池控制并发
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_concurrent) as executor:
            future_to_url = {executor.submit(self.crawler.crawl_and_clean, url): url for url in urls}
            
            for future in concurrent.futures.as_completed(future_to_url):
                url = future_to_url[future]
                try:
                    result = future.result(timeout=30)
                    self.results.append(result)
                except Exception as e:
                    logger.error(f"[ERROR] Failed for {url}: {e}")
                    self.results.append({
                        'url': url,
                        'error': str(e),
                        'success': False
                    })
        
        # 生成汇总报告
        self.generate_summary_report()
        
        return self.results
    
    def generate_summary_report(self):
        """生成处理汇总报告"""
        success_count = sum(1 for r in self.results if r.get('success', True) and r.get('is_valid', True))
        total_count = len(self.results)
        
        summary = {
            'total_urls': total_count,
            'successful': success_count,
            'failed': total_count - success_count,
            'processing_time': datetime.now().isoformat(),
            'results': self.results
        }
        
        report_path = Path(LOG_DIR) / f"summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        import json
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        
        logger.info(f"[REPORT] Summary report saved to: {report_path}")
        logger.info(f"[SUCCESS] Success rate: {success_count}/{total_count} ({success_count/total_count*100:.1f}%)")

# ==================== 主执行程序 ====================
def main():
    """主函数"""
    logger.info("=" * 50)
    logger.info("[START] Starting FastAPI Documentation Crawler")
    logger.info("=" * 50)
    
    # 初始化清洗器和爬虫
    cleaner = DataCleaner()
    crawler = SmartCrawler(cleaner)
    
    # 批量处理
    processor = BatchProcessor(crawler)
    results = processor.process_urls(URLS)
    
    # 输出简要结果
    logger.info("\n" + "=" * 50)
    logger.info("[COMPLETE] Processing Complete!")
    logger.info("=" * 50)
    
    for result in results:
        if result.get('success', True):
            status = "[OK]" if result.get('is_valid', True) else "[WARNING]"
            logger.info(f"{status} {result['url']}")
            if result.get('issues'):
                for issue in result['issues']:
                    logger.info(f"   - {issue}")
        else:
            logger.info(f"[ERROR] {result['url']}: {result.get('error', 'Unknown error')}")

if __name__ == "__main__":
    results, quality_report = main_with_quality_check()


# ==================== 质量检查器 ====================
import json
from collections import Counter

class QualityChecker:
    """质量检查器"""

    def __init__(self, data_dir="./data/cleaned"):
        self.data_dir = Path(data_dir)

    def analyze_single_file(self, filepath):
        """分析单个文件质量"""
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()

        stats = {
            'filename': filepath.name,
            'file_size_kb': len(content) / 1024,
            'total_chars': len(content),
            'total_words': len(content.split()),
            'total_lines': content.count('\n') + 1,
            'chinese_chars': sum(1 for c in content if '\u4e00' <= c <= '\u9fff'),
            'english_words': len(re.findall(r'\b[a-zA-Z]+\b', content)),
            'code_blocks': content.count('```'),
            'links': len(re.findall(r'\[.*?\]\(.*?\)', content)),
            'images': len(re.findall(r'!\[.*?\]\(.*?\)', content)),
            'headers': len(re.findall(r'^#+\s', content, re.MULTILINE)),
            'metadata_lines': content.count('<!--'),
        }

        # 检查潜在问题
        issues = []

        # 1. 检查长度
        if stats['total_chars'] < 500:
            issues.append("内容过短")

        # 2. 检查中英文比例（针对中文文档）
        if stats['chinese_chars'] > 0:
            chinese_ratio = stats['chinese_chars'] / stats['total_chars']
            if chinese_ratio < 0.1:
                issues.append(f"中文比例过低: {chinese_ratio:.1%}")

        # 3. 检查代码块完整性
        if stats['code_blocks'] % 2 != 0:
            issues.append("代码块可能未闭合")

        # 4. 检查链接有效性
        broken_links = re.findall(r'\]\(\s*(?!http)', content)
        if broken_links:
            issues.append(f"发现{len(broken_links)}个可能损坏的链接")

        # 5. 检查乱码
        common_garbled_patterns = [
            r'[\ufffd]',  # 替换字符 �
            r'[\x80-\xff]{2,}',  # 连续的非ASCII字符（可能是乱码）
            r'[\uFF00-\uFFFF]',  # 特殊区域字符
        ]

        for pattern in common_garbled_patterns:
            matches = re.findall(pattern, content)
            if matches:
                issues.append(f"发现{len(matches)}个潜在乱码字符")
                # 显示前5个示例
                sample = ' | '.join(set(matches[:5]))
                issues[-1] += f" (示例: {sample})"
                break

        # 6. 检查重复内容
        lines = content.split('\n')
        line_counts = Counter(lines)
        duplicate_lines = [(line, count) for line, count in line_counts.items()
                          if count > 3 and len(line.strip()) > 20]
        if duplicate_lines:
            issues.append(f"发现{len(duplicate_lines)}行重复内容")

        stats['issues'] = issues
        stats['issue_count'] = len(issues)
        stats['quality_score'] = 100 - (len(issues) * 10)  # 简单评分

        return stats

    def generate_quality_report(self):
        """生成完整的质量报告"""
        all_files = list(self.data_dir.glob("*.md"))
        all_stats = []

        for filepath in all_files:
            stats = self.analyze_single_file(filepath)
            all_stats.append(stats)

        # 汇总统计
        total_stats = {
            'total_files': len(all_files),
            'total_issues': sum(s['issue_count'] for s in all_stats),
            'avg_chars': sum(s['total_chars'] for s in all_stats) / len(all_files) if all_files else 0,
            'avg_words': sum(s['total_words'] for s in all_stats) / len(all_files) if all_files else 0,
            'avg_score': sum(s['quality_score'] for s in all_stats) / len(all_files) if all_files else 0,
            'files_with_issues': sum(1 for s in all_stats if s['issue_count'] > 0),
            'issue_types': Counter([issue for s in all_stats for issue in s['issues']]),
            'file_details': all_stats,
        }

        # 保存报告
        report_path = Path(LOG_DIR) / "quality_report.json"
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(total_stats, f, ensure_ascii=False, indent=2)

        # 打印摘要
        self.print_summary(total_stats)

        return total_stats

    def print_summary(self, stats):
        """打印质量摘要"""
        print("=" * 60)
        print("📊 爬取质量检查报告")
        print("=" * 60)
        print(f"📁 文件总数: {stats['total_files']}")
        print(f"⚠️  有问题的文件: {stats['files_with_issues']}/{stats['total_files']}")
        print(f"🔢 平均字数: {stats['avg_words']:.0f}")
        print(f"⭐ 平均质量分: {stats['avg_score']:.1f}/100")
        print(f"❌ 总问题数: {stats['total_issues']}")
        print("\n📈 问题类型分布:")
        for issue_type, count in stats['issue_types'].most_common():
            print(f"  - {issue_type}: {count}次")

        print("\n📋 详细文件质量:")
        for file_stat in sorted(stats['file_details'], key=lambda x: x['quality_score']):
            status = "[OK]" if file_stat['issue_count'] == 0 else "[WARNING]"
            print(f"{status} {file_stat['filename']}: {file_stat['quality_score']:.0f}分 "
                  f"({file_stat['total_words']}字, {file_stat['issue_count']}个问题)")
            if file_stat['issues']:
                for issue in file_stat['issues'][:3]:  # 只显示前3个问题
                    print(f"    - {issue}")

# ==================== 扩展主函数 ====================
def main_with_quality_check():
    """带质量检查的主函数"""
    logger.info("=" * 50)
    logger.info("[START] Starting FastAPI Documentation Crawler with Quality Check")
    logger.info("=" * 50)

    # 初始化清洗器和爬虫
    cleaner = DataCleaner()
    crawler = SmartCrawler(cleaner)

    # 批量处理
    processor = BatchProcessor(crawler)
    results = processor.process_urls(URLS)

    # 输出简要结果
    logger.info("\n" + "=" * 50)
    logger.info("[COMPLETE] Processing Complete!")
    logger.info("=" * 50)

    for result in results:
        if result.get('success', True):
            status = "[OK]" if result.get('is_valid', True) else "[WARNING]"
            logger.info(f"{status} {result['url']}")
            if result.get('issues'):
                for issue in result['issues']:
                    logger.info(f"   - {issue}")
        else:
            logger.info(f"[ERROR] {result['url']}: {result.get('error', 'Unknown error')}")

    # 执行质量检查
    logger.info("\n" + "=" * 50)
    logger.info("[QUALITY] Starting Quality Analysis...")
    logger.info("=" * 50)

    checker = QualityChecker()
    quality_report = checker.generate_quality_report()

    # 保存质量检查结果到日志
    logger.info(f"[QUALITY] Quality report saved to: {LOG_DIR}/quality_report.json")

    return results, quality_report