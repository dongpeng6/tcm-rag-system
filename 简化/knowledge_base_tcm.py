#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
中医知识库构建系统
负责将爬取的中医古籍数据构建成知识库
"""

import os
import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import hashlib

from rich.progress import Progress, TaskID
from rich.console import Console

from crawler_tcm import TraditionalMedicineCrawler, ChapterInfo
from cleaner_tcm import TraditionalMedicineCleaner

logger = logging.getLogger("crawler_tcm")

class TraditionalMedicineKnowledgeBase:
    """中医知识库专用构建器"""

    def __init__(self, output_dir: str = "./data/tcm_knowledge"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 知识库目录结构
        self.dirs = {
            'raw': self.output_dir / 'raw',
            'cleaned': self.output_dir / 'cleaned',
            'structured': self.output_dir / 'structured',
            'metadata': self.output_dir / 'metadata',
            'reports': self.output_dir / 'reports',
        }

        for dir_path in self.dirs.values():
            dir_path.mkdir(exist_ok=True)

        # 初始化清洗器
        self.cleaner = TraditionalMedicineCleaner()

        # 统计信息
        self.stats = {
            'books_processed': 0,
            'chapters_processed': 0,
            'total_words': 0,
            'total_chars': 0,
            'total_formulas': 0,
            'total_herbs': 0,
            'total_symptoms': 0,
            'total_concepts': 0,
        }

    def process_book(self, book_name: str, chapters_data: List[Dict],
                    progress: Optional[Progress] = None,
                    book_task: Optional[TaskID] = None) -> Dict:
        """处理整本书籍"""
        logger.info(f"正在处理书籍: 《{book_name}》")

        book_metadata = {
            'book_name': book_name,
            'total_chapters': len(chapters_data),
            'processing_date': datetime.now().isoformat(),
            'chapters': [],
            'statistics': {},
        }

        # 处理每个章节
        chapter_progress = None
        if progress:
            chapter_progress = progress.add_task(
                f"处理《{book_name}》章节",
                total=len(chapters_data),
                description=f"处理《{book_name}》"
            )

        for i, chapter_data in enumerate(chapters_data):
            try:
                chapter_result = self.process_chapter(book_name, chapter_data)

                book_metadata['chapters'].append(chapter_result['metadata'])
                self.stats['chapters_processed'] += 1

                # 更新统计
                self.update_book_stats(book_metadata, chapter_result)

                if chapter_progress:
                    progress.update(chapter_progress, advance=1)

                logger.debug(f"✅ 第 {i+1}/{len(chapters_data)} 章节处理完成: {chapter_data.get('title', '未知')}")

            except Exception as e:
                logger.error(f"❌ 处理章节失败: {chapter_data.get('title', '未知')} - {e}")
                continue

        # 保存书籍元数据
        self.save_book_metadata(book_name, book_metadata)

        # 更新总统计
        self.stats['books_processed'] += 1

        if book_task:
            progress.update(book_task, advance=1)

        logger.info(f"✅ 《{book_name}》处理完成: {len(chapters_data)} 章节")
        return book_metadata

    def process_chapter(self, book_name: str, chapter_data: Dict) -> Dict:
        """处理单个章节"""
        # 获取原始内容
        raw_content = chapter_data.get('content', '')
        url = chapter_data.get('url', '')
        chapter_title = chapter_data.get('title', '未知章节')

        # 清洗和结构化
        cleaned_content, structured_data = self.cleaner.clean_classical_text(
            raw_content,
            {'book': book_name, 'chapter': chapter_title}
        )

        # 生成文件ID
        chapter_id = hashlib.md5(f"{book_name}_{chapter_title}".encode()).hexdigest()[:12]

        # 保存清洗后的数据
        metadata = self.cleaner.save_cleaned_data(
            book_name,
            {
                'title': chapter_title,
                'url': url,
                'cleaned_content': cleaned_content,
                'structured_data': structured_data,
            },
            self.output_dir
        )

        return {
            'metadata': metadata,
            'cleaned_content': cleaned_content,
            'structured_data': structured_data,
        }

    def update_book_stats(self, book_metadata: Dict, chapter_result: Dict):
        """更新书籍统计信息"""
        chapter_meta = chapter_result['metadata']
        structured_data = chapter_result['structured_data']

        # 更新字数统计
        book_metadata['statistics']['total_words'] = book_metadata['statistics'].get('total_words', 0) + chapter_meta.get('word_count', 0)
        book_metadata['statistics']['total_chars'] = book_metadata['statistics'].get('total_chars', 0) + chapter_meta.get('char_count', 0)

        # 更新结构化数据统计
        extractions = structured_data.get('extractions', {})
        book_metadata['statistics']['total_formulas'] = book_metadata['statistics'].get('total_formulas', 0) + extractions.get('total_formulas', 0)
        book_metadata['statistics']['total_herbs'] = book_metadata['statistics'].get('total_herbs', 0) + extractions.get('total_herbs', 0)
        book_metadata['statistics']['total_symptoms'] = book_metadata['statistics'].get('total_symptoms', 0) + extractions.get('total_symptoms', 0)
        book_metadata['statistics']['total_concepts'] = book_metadata['statistics'].get('total_concepts', 0) + extractions.get('total_concepts', 0)

    def save_book_metadata(self, book_name: str, book_metadata: Dict):
        """保存书籍元数据"""
        metadata_file = self.dirs['metadata'] / f"{book_name}_metadata.json"
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(book_metadata, f, ensure_ascii=False, indent=2)

    def build_knowledge_graph(self, books_metadata: List[Dict],
                             progress: Optional[Progress] = None,
                             task_id: Optional[TaskID] = None) -> Dict:
        """构建中医知识图谱"""
        logger.info("正在构建中医知识图谱...")

        graph = {
            'nodes': [],
            'edges': [],
            'types': {
                'chapter': [],
                'formula': [],
                'herb': [],
                'symptom': [],
                'concept': [],
            },
            'statistics': {
                'total_nodes': 0,
                'total_edges': 0,
                'node_distribution': {},
            }
        }

        # 添加章节节点
        for book_meta in books_metadata:
            for chapter in book_meta.get('chapters', []):
                chapter_node = {
                    'id': chapter['id'],
                    'type': 'chapter',
                    'label': f"{chapter['book']} - {chapter['title']}",
                    'properties': chapter,
                }
                graph['nodes'].append(chapter_node)
                graph['types']['chapter'].append(chapter_node)

                # 从结构化数据中提取并添加其他节点
                structured_file = self.dirs['structured'] / chapter['structured_file']
                if structured_file.exists():
                    with open(structured_file, 'r', encoding='utf-8') as f:
                        structured_data = json.load(f)

                    # 添加方剂节点和边
                    for formula in structured_data.get('formulas', []):
                        formula_id = hashlib.md5(formula['name'].encode()).hexdigest()[:10]
                        formula_node = {
                            'id': formula_id,
                            'type': 'formula',
                            'label': formula['name'],
                            'properties': formula,
                        }

                        # 避免重复添加
                        if formula_id not in [n['id'] for n in graph['nodes']]:
                            graph['nodes'].append(formula_node)
                            graph['types']['formula'].append(formula_node)

                        # 添加章节-方剂边
                        edge = {
                            'source': chapter['id'],
                            'target': formula_id,
                            'type': 'contains',
                            'label': '包含方剂',
                            'properties': {'confidence': formula.get('confidence', 0.5)},
                        }
                        graph['edges'].append(edge)

                    # 添加中药节点和边
                    for herb in structured_data.get('herbs', []):
                        if not herb.get('name'):
                            continue
                        herb_id = hashlib.md5(herb['name'].encode()).hexdigest()[:10]
                        herb_node = {
                            'id': herb_id,
                            'type': 'herb',
                            'label': herb['name'],
                            'properties': herb,
                        }

                        if herb_id not in [n['id'] for n in graph['nodes']]:
                            graph['nodes'].append(herb_node)
                            graph['types']['herb'].append(herb_node)

                        edge = {
                            'source': chapter['id'],
                            'target': herb_id,
                            'type': 'mentions',
                            'label': '提及中药',
                            'properties': {'confidence': herb.get('confidence', 0.5)},
                        }
                        graph['edges'].append(edge)

                    # 添加证候节点和边
                    for symptom in structured_data.get('symptoms', []):
                        if not symptom.get('description'):
                            continue
                        symptom_id = hashlib.md5(symptom['description'].encode()).hexdigest()[:10]
                        symptom_node = {
                            'id': symptom_id,
                            'type': 'symptom',
                            'label': symptom['description'][:20] + '...',
                            'properties': symptom,
                        }

                        if symptom_id not in [n['id'] for n in graph['nodes']]:
                            graph['nodes'].append(symptom_node)
                            graph['types']['symptom'].append(symptom_node)

                        edge = {
                            'source': chapter['id'],
                            'target': symptom_id,
                            'type': 'describes',
                            'label': '描述证候',
                            'properties': {'confidence': symptom.get('confidence', 0.5)},
                        }
                        graph['edges'].append(edge)

        # 统计节点分布
        node_distribution = {}
        for node in graph['nodes']:
            node_type = node['type']
            node_distribution[node_type] = node_distribution.get(node_type, 0) + 1

        graph['statistics']['total_nodes'] = len(graph['nodes'])
        graph['statistics']['total_edges'] = len(graph['edges'])
        graph['statistics']['node_distribution'] = node_distribution

        # 保存知识图谱
        graph_file = self.dirs['metadata'] / 'knowledge_graph.json'
        with open(graph_file, 'w', encoding='utf-8') as f:
            json.dump(graph, f, ensure_ascii=False, indent=2)

        logger.info(f"✅ 知识图谱构建完成: {len(graph['nodes'])} 个节点, {len(graph['edges'])} 条边")
        return graph

    def generate_final_report(self, books_metadata: List[Dict], knowledge_graph: Dict) -> Dict:
        """生成最终报告"""
        # 统计总信息
        total_books = len(books_metadata)
        total_chapters = sum(len(b.get('chapters', [])) for b in books_metadata)
        total_formulas = sum(b.get('statistics', {}).get('total_formulas', 0) for b in books_metadata)
        total_herbs = sum(b.get('statistics', {}).get('total_herbs', 0) for b in books_metadata)
        total_symptoms = sum(b.get('statistics', {}).get('total_symptoms', 0) for b in books_metadata)
        total_concepts = sum(b.get('statistics', {}).get('total_concepts', 0) for b in books_metadata)
        total_words = sum(b.get('statistics', {}).get('total_words', 0) for b in books_metadata)
        total_chars = sum(b.get('statistics', {}).get('total_chars', 0) for b in books_metadata)

        # 书籍详情
        books_details = []
        for book_meta in books_metadata:
            chapters_with_data = [c for c in book_meta.get('chapters', []) if c.get('char_count', 0) > 0]
            if chapters_with_data:
                avg_difficulty = sum(1 for c in chapters_with_data if '高' in c.get('difficulty', '')) / len(chapters_with_data)
                avg_difficulty_str = '高' if avg_difficulty > 0.5 else '中' if avg_difficulty > 0.2 else '低'
            else:
                avg_difficulty_str = '未知'

            book_detail = {
                'name': book_meta['book_name'],
                'chapters': len(book_meta.get('chapters', [])),
                'word_count': book_meta.get('statistics', {}).get('total_words', 0),
                'char_count': book_meta.get('statistics', {}).get('total_chars', 0),
                'formula_count': book_meta.get('statistics', {}).get('total_formulas', 0),
                'herb_count': book_meta.get('statistics', {}).get('total_herbs', 0),
                'symptom_count': book_meta.get('statistics', {}).get('total_symptoms', 0),
                'concept_count': book_meta.get('statistics', {}).get('total_concepts', 0),
                'avg_difficulty': avg_difficulty_str,
            }
            books_details.append(book_detail)

        # 构建报告
        report = {
            'summary': {
                'total_books': total_books,
                'total_chapters': total_chapters,
                'total_formulas': total_formulas,
                'total_herbs': total_herbs,
                'total_symptoms': total_symptoms,
                'total_concepts': total_concepts,
                'total_words': total_words,
                'total_chars': total_chars,
                'processing_date': datetime.now().isoformat(),
            },
            'books': books_details,
            'knowledge_graph_stats': {
                'total_nodes': knowledge_graph['statistics']['total_nodes'] if knowledge_graph else 0,
                'total_edges': knowledge_graph['statistics']['total_edges'] if knowledge_graph else 0,
                'node_distribution': knowledge_graph['statistics'].get('node_distribution', {}) if knowledge_graph else {},
            },
            'data_quality': {
                'avg_chars_per_chapter': total_chars // max(total_chapters, 1),
                'avg_words_per_chapter': total_words // max(total_chapters, 1),
                'formula_coverage': total_formulas // max(total_chapters, 1),
                'herb_coverage': total_herbs // max(total_chapters, 1),
                'symptom_coverage': total_symptoms // max(total_chapters, 1),
            },
            'recommendations': self.generate_recommendations(books_metadata, knowledge_graph),
        }

        # 保存报告
        report_file = self.dirs['reports'] / f"crawl_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        logger.info(f"✅ 最终报告已保存: {report_file}")
        return report

    def generate_recommendations(self, books_metadata: List[Dict], knowledge_graph: Dict) -> List[str]:
        """生成改进建议"""
        recommendations = []

        # 检查数据质量
        total_chapters = sum(len(b.get('chapters', [])) for b in books_metadata)
        total_chars = sum(b.get('statistics', {}).get('total_chars', 0) for b in books_metadata)

        if total_chars < 100000:  # 少于10万字
            recommendations.append("当前数据量较少，建议增加更多中医经典文献以提升RAG效果")

        if total_chapters < 20:
            recommendations.append("章节数量较少，建议扩展《伤寒论》《金匮要略》等更多经典")

        # 检查知识图谱
        formula_count = knowledge_graph['statistics']['node_distribution'].get('formula', 0)
        herb_count = knowledge_graph['statistics']['node_distribution'].get('herb', 0)

        if formula_count < 50:
            recommendations.append("方剂数量较少，建议增加《医方集解》等方书内容")

        if herb_count < 100:
            recommendations.append("中药数量较少，建议增加《本草纲目》等本草内容")

        # 检查数据分布
        chapter_difficulties = []
        for book_meta in books_metadata:
            for chapter in book_meta.get('chapters', []):
                difficulty = chapter.get('difficulty', '未知')
                if '高' in difficulty:
                    chapter_difficulties.append('高')
                elif '中' in difficulty:
                    chapter_difficulties.append('中')
                elif '低' in difficulty:
                    chapter_difficulties.append('低')

        if chapter_difficulties:
            high_ratio = chapter_difficulties.count('高') / len(chapter_difficulties)
            if high_ratio > 0.7:
                recommendations.append("文言文比例较高，建议增加白话文注释版本以提升可读性")

        if not recommendations:
            recommendations.append("数据质量良好，可直接用于RAG系统")

        return recommendations

    def print_final_summary(self, report: Dict):
        """打印最终摘要"""
        console = Console()
        summary = report['summary']

        console.print("\n" + "=" * 80, style="bold blue")
        console.print("📈 中医古籍爬取成果摘要", style="bold blue")
        console.print("=" * 80, style="bold blue")

        console.print(f"📚 处理书籍: {summary['total_books']}本", style="green")
        console.print(f"📑 总章节数: {summary['total_chapters']}章", style="green")
        console.print(f"🔤 总字数: {summary['total_words']:,}字", style="green")
        console.print(f"📊 总字符数: {summary['total_chars']:,}字符", style="green")
        console.print(f"💊 提取方剂: {summary['total_formulas']}个", style="green")
        console.print(f"🌿 提取中药: {summary['total_herbs']}味", style="green")
        console.print(f"🩺 提取证候: {summary['total_symptoms']}种", style="green")
        console.print(f"🧠 提取概念: {summary['total_concepts']}个", style="green")
        # 知识图谱信息（可能不存在）
        if 'knowledge_graph_stats' in report:
            console.print(f"🧩 知识图谱: {report['knowledge_graph_stats']['total_nodes']}个节点, {report['knowledge_graph_stats']['total_edges']}条边", style="green")
        else:
            console.print("🧩 知识图谱: 未构建", style="yellow")

        console.print("\n📖 书籍详情:", style="bold yellow")
        for book in report['books']:
            console.print(f"  • 《{book['name']}》: {book['chapters']}章, {book['word_count']:,}字, {book['formula_count']}方, 难度:{book['avg_difficulty']}", style="yellow")

        console.print("\n💡 改进建议:", style="bold magenta")
        for i, rec in enumerate(report['recommendations'], 1):
            console.print(f"  {i}. {rec}", style="magenta")

        console.print("\n📁 数据文件位置:", style="bold cyan")
        console.print(f"  • 清洗后文本: {self.dirs['cleaned']}", style="cyan")
        console.print(f"  • 结构化数据: {self.dirs['structured']}", style="cyan")
        console.print(f"  • 元数据: {self.dirs['metadata']}", style="cyan")
        console.print(f"  • 报告: {self.dirs['reports']}", style="cyan")
        console.print("=" * 80, style="bold blue")