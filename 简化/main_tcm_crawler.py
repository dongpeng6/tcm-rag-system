#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
中医古籍爬取主程序
整合爬虫、清洗、知识库构建等功能
"""

import os
import json
import logging
import argparse
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime
import time

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.panel import Panel
from rich.table import Table
from rich.console import Console

from crawler_tcm import TraditionalMedicineCrawler, ChapterInfo
from knowledge_base_tcm import TraditionalMedicineKnowledgeBase

# 导入日志设置
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from crawler_tcm import setup_logging, logger

console = Console()

# 默认中医书籍配置
DEFAULT_TCM_BOOKS = [
    {
        'name': '黄帝内经',
        'url': 'https://ctext.org/huangdi-neijing',
        'type': '理论经典',
        'description': '中医理论奠基之作，包含素问和灵枢两部分',
    },
    {
        'name': '伤寒论',
        'url': 'https://ctext.org/shang-han-lun',
        'type': '方书经典',
        'description': '张仲景著，辨证论治的典范',
    },
    {
        'name': '金匮要略',
        'url': 'https://ctext.org/jin-gui-yao-lue',
        'type': '方书经典',
        'description': '张仲景著，内科杂病专著',
    },
    {
        'name': '温病条辨',
        'url': 'https://ctext.org/wen-bing-tiao-bian',
        'type': '温病经典',
        'description': '吴鞠通著，温病学派代表作',
    },
]

def load_config(config_file: str) -> Dict:
    """加载配置文件"""
    if not os.path.exists(config_file):
        logger.warning(f"配置文件不存在: {config_file}，使用默认配置")
        return {'books': DEFAULT_TCM_BOOKS}

    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            config = json.load(f)
        logger.info(f"已加载配置文件: {config_file}")
        return config
    except Exception as e:
        logger.error(f"配置文件加载失败: {e}")
        return {'books': DEFAULT_TCM_BOOKS}

def validate_books(books: List[Dict]) -> List[Dict]:
    """验证书籍配置"""
    validated_books = []

    for book in books:
        if not isinstance(book, dict):
            logger.warning(f"无效的书籍配置: {book}")
            continue

        required_fields = ['name', 'url']
        if not all(field in book for field in required_fields):
            logger.warning(f"书籍配置缺少必需字段: {book}")
            continue

        validated_book = {
            'name': book['name'],
            'url': book['url'],
            'type': book.get('type', '古籍'),
            'description': book.get('description', ''),
        }
        validated_books.append(validated_book)

    return validated_books

def main_tcm_crawler(config_file: str = "config_tcm.json",
                    output_dir: str = "./data/tcm_knowledge",
                    max_books: int = None,
                    max_chapters: int = None,
                    force: bool = False,
                    debug: bool = False):
    """中医古籍爬取主程序"""

    # 1. 加载配置
    console.print(Panel.fit("📚 开始加载中医书籍配置", border_style="blue"))
    config = load_config(config_file)
    books = validate_books(config.get('books', []))

    if not books:
        console.print("❌ 没有有效的书籍配置", style="bold red")
        return

    # 应用限制
    if max_books:
        books = books[:max_books]
        console.print(f"限制处理 {max_books} 本书籍", style="yellow")

    console.print(f"📖 计划处理 {len(books)} 本书籍:", style="bold green")
    for i, book in enumerate(books, 1):
        console.print(f"  {i}. 《{book['name']}》 - {book['type']}", style="green")
        if book.get('description'):
            console.print(f"     {book['description']}", style="dim")

    if debug:
        console.print("\n🐛 调试模式: 仅处理第一本书的第一章", style="bold yellow")
        books = books[:1]
        max_chapters = 1

    # 2. 初始化组件
    console.print(Panel.fit("🕷️ 初始化爬虫和知识库", border_style="cyan"))
    crawler = TraditionalMedicineCrawler()
    kb = TraditionalMedicineKnowledgeBase(output_dir)

    # 3. 创建主进度条
    all_books_metadata = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TextColumn("{task.completed}/{task.total}"),
        console=console,
    ) as progress:

        # 书籍级进度
        books_task = progress.add_task("📚 正在处理书籍...", total=len(books))

        for book_info in books:
            try:
                console.print(f"\n{'='*60}")
                console.print(f"📚 开始处理: 《{book_info['name']}》", style="bold blue")

                # 4. 获取书籍目录结构
                console.print("  📑 正在获取目录结构...")
                chapters = crawler.get_book_structure(book_info['url'])

                if not chapters:
                    console.print(f"  ⚠️  未找到章节: {book_info['name']}", style="yellow")
                    progress.update(books_task, advance=1)
                    continue

                # 应用章节限制
                if max_chapters:
                    chapters = chapters[:max_chapters]
                    console.print(f"  限制处理 {max_chapters} 个章节", style="yellow")

                console.print(f"  ✅ 找到 {len(chapters)} 个章节")

                # 5. 爬取所有章节
                console.print("  🕷️ 开始爬取章节内容...")

                # 章节级进度
                chapters_task = progress.add_task(f"  {book_info['name']} 章节爬取", total=len(chapters))

                chapters_data = []
                crawl_errors = []

                for i, chapter in enumerate(chapters, 1):
                    try:
                        # 爬取章节内容
                        chapter = crawler.fetch_chapter_content(chapter)
                        if chapter.content:
                            chapters_data.append({
                                'title': chapter.title,
                                'url': chapter.url,
                                'content': chapter.content,
                                'word_count': chapter.word_count,
                                'char_count': chapter.char_count,
                            })
                        else:
                            console.print(f"    ⚠️  章节内容为空: {chapter.title}", style="yellow")

                    except Exception as e:
                        error_msg = f"第 {i} 章: {chapter.title} - {e}"
                        crawl_errors.append(error_msg)
                        console.print(f"    ❌ 爬取失败: {error_msg}", style="red")

                    progress.update(chapters_task, advance=1)

                progress.remove_task(chapters_task)

                if crawl_errors:
                    console.print(f"  ⚠️  共有 {len(crawl_errors)} 个错误", style="yellow")
                    for error in crawl_errors[:3]:  # 只显示前3个错误
                        console.print(f"    {error}", style="red")

                if not chapters_data:
                    console.print(f"  ❌ 《{book_info['name']}》没有成功爬取的内容", style="red")
                    progress.update(books_task, advance=1)
                    continue

                # 6. 处理整本书
                console.print("  🧹 正在构建知识库...")
                book_metadata = kb.process_book(book_info['name'], chapters_data)
                all_books_metadata.append(book_metadata)

                # 7. 统计信息
                total_chars = sum(c['char_count'] for c in chapters_data)
                total_words = sum(c['word_count'] for c in chapters_data)

                console.print(f"  ✅ 《{book_info['name']}》处理完成！", style="bold green")
                console.print(f"     📊 数据统计:", style="green")
                console.print(f"        • 章节数: {len(chapters_data)}/{len(chapters)}", style="green")
                console.print(f"        • 总字数: {total_words:,}字", style="green")
                console.print(f"        • 总字符数: {total_chars:,}字符", style="green")

                # 8. 保存章节级元数据
                chapters_meta_file = kb.output_dir / 'metadata' / f"{book_info['name']}_chapters.json"
                with open(chapters_meta_file, 'w', encoding='utf-8') as f:
                    json.dump({
                        'book': book_info,
                        'chapters': chapters_data,
                        'statistics': {
                            'total_chars': total_chars,
                            'total_words': total_words,
                            'avg_chars_per_chapter': total_chars // len(chapters_data),
                            'crawl_errors': crawl_errors,
                        },
                        'processing_date': datetime.now().isoformat(),
                    }, f, ensure_ascii=False, indent=2)

            except Exception as e:
                console.print(f"❌ 处理《{book_info['name']}》失败: {e}", style="red")
                logger.error(f"处理《{book_info['name']}》失败: {e}", exc_info=True)

            progress.update(books_task, advance=1)

    # 9. 构建知识图谱
    if all_books_metadata:
        console.print(Panel.fit("🧠 构建中医知识图谱", border_style="magenta"))
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
        ) as progress:
            graph_task = progress.add_task("正在构建知识图谱...", total=100)
            knowledge_graph = kb.build_knowledge_graph(all_books_metadata, progress, graph_task)

        # 10. 生成最终报告
        console.print(Panel.fit("📊 生成最终报告", border_style="yellow"))
        report = kb.generate_final_report(all_books_metadata, knowledge_graph)

        # 11. 打印摘要
        kb.print_final_summary(report)

        # 12. 保存总报告
        total_stats = crawler.stats
        final_report = {
            'crawl_session': {
                'start_time': config.get('start_time', datetime.now().isoformat()),
                'end_time': datetime.now().isoformat(),
                'config_file': config_file,
                'output_dir': str(output_dir),
                'books_processed': len(all_books_metadata),
                'total_chapters': sum(len(b.get('chapters', [])) for b in all_books_metadata),
                'crawl_stats': total_stats,
            },
            'detailed_report': report,
        }

        final_report_file = kb.output_dir / 'reports' / f"final_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(final_report_file, 'w', encoding='utf-8') as f:
            json.dump(final_report, f, ensure_ascii=False, indent=2)

        console.print(f"\n📄 完整报告已保存: {final_report_file}", style="bold cyan")
    else:
        console.print("❌ 没有成功处理的书籍", style="bold red")

    console.print(Panel.fit("🎉 中医古籍知识爬取完成！", border_style="green"))

def create_sample_config():
    """创建示例配置文件"""
    config = {
        "description": "中医古籍爬取配置文件",
        "version": "1.0",
        "books": [
            {
                "name": "黄帝内经",
                "url": "https://ctext.org/huangdi-neijing",
                "type": "理论经典",
                "description": "中医理论奠基之作"
            },
            {
                "name": "伤寒论",
                "url": "https://ctext.org/shang-han-lun",
                "type": "方书经典",
                "description": "张仲景著，辨证论治典范"
            }
        ]
    }

    config_file = "config_tcm.json"
    if os.path.exists(config_file):
        console.print(f"⚠️  配置文件已存在: {config_file}", style="yellow")
        return

    with open(config_file, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

    console.print(f"✅ 示例配置文件已创建: {config_file}", style="green")

def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="中医古籍专用爬虫系统",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python main_tcm_crawler.py                    # 使用默认配置
  python main_tcm_crawler.py --config my.json   # 使用自定义配置
  python main_tcm_crawler.py --debug            # 调试模式
  python main_tcm_crawler.py --max-books 2      # 限制处理2本书
  python main_tcm_crawler.py --create-config    # 创建示例配置文件
        """
    )

    parser.add_argument('--config', '-c', default='config_tcm.json',
                       help='配置文件路径 (默认: config_tcm.json)')
    parser.add_argument('--output', '-o', default='./data/tcm_knowledge',
                       help='输出目录 (默认: ./data/tcm_knowledge)')
    parser.add_argument('--max-books', type=int,
                       help='限制处理的书籍数量')
    parser.add_argument('--max-chapters', type=int,
                       help='限制每本书的章节数量')
    parser.add_argument('--force', action='store_true',
                       help='强制覆盖已有数据')
    parser.add_argument('--debug', action='store_true',
                       help='调试模式，仅处理第一本书的第一章')
    parser.add_argument('--create-config', action='store_true',
                       help='创建示例配置文件并退出')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='显示详细日志')

    args = parser.parse_args()

    # 设置日志级别
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("已启用详细日志")

    # 创建配置文件
    if args.create_config:
        create_sample_config()
        return

    # 检查输出目录
    output_dir = Path(args.output)
    if output_dir.exists() and not args.force:
        console.print(f"⚠️  输出目录已存在: {output_dir}", style="yellow")
        console.print("请使用 --force 强制覆盖，或指定其他目录", style="yellow")
        return

    # 执行爬取
    main_tcm_crawler(
        config_file=args.config,
        output_dir=args.output,
        max_books=args.max_books,
        max_chapters=args.max_chapters,
        force=args.force,
        debug=args.debug,
    )

if __name__ == "__main__":
    main()