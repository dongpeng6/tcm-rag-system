#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
中医古籍专用清洗系统
专门处理中医古籍的文本清洗、术语标准化、结构化提取等
"""

import os
import re
import json
import logging
from typing import List, Dict, Tuple, Optional, Any
from pathlib import Path
from datetime import datetime
import hashlib

from rich.progress import Progress, TaskID

logger = logging.getLogger("crawler_tcm")

class TraditionalMedicineCleaner:
    """中医古籍专用清洗器"""

    def __init__(self):
        # 中医特定的清洗规则
        self.rules = {
            # 需要保留的特殊标签（注释、药方等）
            'preserve_tags': ['ruby', 'rt', 'rp', 'small', 'sup', 'sub'],

            # 中医特定的无用内容
            'unwanted_patterns': [
                r'【\s*扫码关注\s*】.*?$',
                r'^本文章由.*?整理$',
                r'^上一篇：.*?下一篇：',
                r'^相关推荐：.*?$',
                r'^【广告】.*?$',
                r'^赞助商链接.*?$',
                r'^免责声明.*?$',
                r'^版权说明.*?$',
                r'^返回目录.*?$',
                r'^打印.*?关闭.*?字体.*?$',
            ],

            # 古今字、异体字映射表（需要扩充）
            'character_mapping': {
                # 常见古今字
                '衂': '衄',      # 鼻衄
                '踈': '疏',      # 疏通
                '痺': '痹',      # 痹症
                '飮': '饮',      # 饮食
                '畄': '留',      # 停留
                '汚': '污',      # 污秽
                '癈': '废',      # 废
                '薬': '药',      # 药
                '證': '证',      # 证候
                '脈': '脉',      # 脉象
                '臟': '脏',      # 脏腑
                '腑': '腑',      # 脏腑
                '氣': '气',      # 气血
                '血': '血',      # 气血
                '經': '经',      # 经络
                '絡': '络',      # 经络
                '絡': '络',      # 经络
                '癒': '愈',      # 愈合
                '惡': '恶',      # 恶
                '惡': '恶',      # 恶
                '後': '后',      # 后
                '後': '后',      # 后
                '葉': '叶',      # 叶
                '葉': '叶',      # 叶
                '藥': '药',      # 药
                '藥': '药',      # 药
                '證': '证',      # 证候
                '證': '证',      # 证候
                '脈': '脉',      # 脉象
                '脈': '脉',      # 脉象
                '臟': '脏',      # 脏腑
                '臟': '脏',      # 脏腑
                '氣': '气',      # 气血
                '氣': '气',      # 气血
                '經': '经',      # 经络
                '經': '经',      # 经络
            },

            # 中医术语标准化
            'term_standardization': {
                # 避讳字处理
                '元参': '玄参',      # 避康熙帝玄烨讳
                '元明粉': '芒硝',    # 别名
                '早休': '蚤休',      # 别名
                '蚤休': '重楼',      # 正名
                '华盖': '肺',        # 脏腑别称
                '仓廪之官': '脾',    # 经典术语
                '水脏': '肾',        # 别称
                '木脏': '肝',        # 别称
                '火脏': '心',        # 别称
                '金脏': '肺',        # 别称
                '土脏': '脾',        # 别称
                '玄府': '汗孔',      # 别称
                '清道': '肺',        # 别称
                '血府': '脉',        # 别称
                '髓海': '脑',        # 别称
                '血海': '冲脉',      # 别称
                '阳脉之海': '督脉',  # 别称
                '阴脉之海': '任脉',  # 别称
                '十二经脉之海': '冲脉', # 别称
            },

            # 剂量单位标准化（古今换算，需谨慎）
            'measurement_units': {
                '钱': ('克', 3.125),    # 1钱 ≈ 3.125克
                '两': ('克', 31.25),    # 1两 ≈ 31.25克
                '分': ('克', 0.3125),   # 1分 ≈ 0.3125克
                '铢': ('克', 0.65),     # 1铢 ≈ 0.65克
                '升': ('毫升', 200),    # 汉代1升 ≈ 200ml
                '合': ('毫升', 20),     # 汉代1合 ≈ 20ml
                '斗': ('毫升', 2000),   # 汉代1斗 ≈ 2000ml
            },

            # 方剂别名映射
            'formula_aliases': {
                '桂枝汤': ['桂枝', '桂枝剂'],
                '麻黄汤': ['麻黄剂'],
                '小柴胡汤': ['小柴胡'],
                '大柴胡汤': ['大柴胡'],
                '四物汤': ['四物'],
                '四君子汤': ['四君子'],
                '六味地黄丸': ['六味地黄'],
                '八珍汤': ['八珍'],
                '十全大补汤': ['十全大补'],
                '银翘散': ['银翘'],
                '桑菊饮': ['桑菊'],
                '麻杏石甘汤': ['麻杏石甘'],
                '白虎汤': ['白虎'],
                '承气汤': ['承气'],
                '四逆汤': ['四逆'],
                '理中丸': ['理中'],
                '补中益气汤': ['补中益气'],
                '归脾汤': ['归脾'],
                '血府逐瘀汤': ['血府逐瘀'],
                '温经汤': ['温经'],
            },
        }

        # 编译正则表达式
        self.patterns = {
            'chapter_header': re.compile(r'^第[一二三四五六七八九十百千]+[章节篇卷]$'),
            'formula_start': re.compile(r'^【方名】|^【组成】|^方剂：|^处方：|^方药：'),
            'formula_name': re.compile(r'【方名】\s*([^\n]+)'),
            'formula_composition': re.compile(r'【组成】\s*([^\n]+)'),
            'formula_usage': re.compile(r'【用法】\s*([^\n]+)'),
            'formula_indication': re.compile(r'【主治】\s*([^\n]+)'),
            'formula_dosage': re.compile(r'【用量】\s*([^\n]+)'),
            'herb_start': re.compile(r'^【药名】|^【性味】|^中药：|^药材：'),
            'symptom_pattern': re.compile(r'(脉|舌|症|证|病|候)(.*?)'),
            'tongue_description': re.compile(r'舌(苔|质)(.*)'),
            'pulse_description': re.compile(r'脉(象|形|势)(.*)'),
            'herb_pattern': re.compile(r'([^\d，、；,;]+?)(\d+\.?\d*)([克钱gml])'),
        }

        # 中医核心概念词典
        self.concept_dictionary = self.load_concept_dictionary()

    def load_concept_dictionary(self) -> Dict[str, str]:
        """加载中医核心概念词典"""
        return {
            # 八纲辨证
            '表': '表证', '里': '里证', '寒': '寒证', '热': '热证',
            '虚': '虚证', '实': '实证', '阴': '阴证', '阳': '阳证',

            # 病因病机
            '风': '风邪', '寒': '寒邪', '暑': '暑邪', '湿': '湿邪',
            '燥': '燥邪', '火': '火邪', '热': '热邪',

            # 脏腑
            '心': '心脏', '肝': '肝脏', '脾': '脾脏', '肺': '肺脏', '肾': '肾脏',

            # 经络
            '经': '经络', '络': '络脉', '脉': '血脉',

            # 气血津液
            '气': '元气', '血': '血液', '津': '津液', '液': '体液',

            # 诊断
            '望': '望诊', '闻': '闻诊', '问': '问诊', '切': '切诊',
            '脉': '脉诊', '舌': '舌诊',

            # 治则治法
            '汗': '发汗法', '吐': '催吐法', '下': '泻下法', '和': '和解法',
            '温': '温里法', '清': '清热法', '补': '补益法', '消': '消导法',
        }

    def clean_classical_text(self, text: str, book_info: Optional[Dict] = None,
                           progress: Optional[Progress] = None,
                           task_id: Optional[TaskID] = None) -> Tuple[str, Dict]:
        """清洗中医古籍文本"""
        logger.info(f"正在清洗古籍文本: {len(text)} 字符")

        # 步骤1: 基础清理
        text = self.basic_cleaning(text)
        if progress:
            progress.update(task_id, advance=10, description="基础清理完成")

        # 步骤2: 处理古籍特有格式
        text = self.handle_classical_formatting(text)
        if progress:
            progress.update(task_id, advance=15, description="古籍格式处理完成")

        # 步骤3: 字符标准化
        text = self.standardize_characters(text)
        if progress:
            progress.update(task_id, advance=20, description="字符标准化完成")

        # 步骤4: 中医术语标准化
        text = self.standardize_terms(text)
        if progress:
            progress.update(task_id, advance=25, description="术语标准化完成")

        # 步骤5: 结构化提取
        structured_data = self.extract_structured_info(text, book_info)
        if progress:
            progress.update(task_id, advance=20, description="结构化信息提取完成")

        # 步骤6: 添加学习标签
        text = self.add_learning_tags(text, structured_data)
        if progress:
            progress.update(task_id, advance=10, description="学习标签添加完成")

        logger.info("古籍文本清洗完成")
        return text, structured_data

    def basic_cleaning(self, text: str) -> str:
        """基础文本清洗"""
        # 移除多余空白
        text = re.sub(r'\s+', ' ', text)

        # 移除特定广告模式
        for pattern in self.rules['unwanted_patterns']:
            text = re.sub(pattern, '', text, flags=re.MULTILINE | re.IGNORECASE)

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

        return text.strip()

    def handle_classical_formatting(self, text: str) -> str:
        """处理古籍特殊格式"""
        # 1. 处理竖排转横排的遗留问题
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
        text = re.sub(r'(\w)\^(\w)', r'\1（\2）', text)  # 处理注音
        text = re.sub(r'(\w+)\(([^)]+)\)', r'\1（\2）', text)  # 统一括号

        # 3. 处理古籍中的特殊标记
        text = re.sub(r'〖([^〗]*)〗', r'[\1]', text)  # 特殊标记
        text = re.sub(r'〔([^〕]*)〕', r'(\1)', text)  # 注释

        return text

    def standardize_characters(self, text: str) -> str:
        """字符标准化：古今字、异体字"""
        for old_char, new_char in self.rules['character_mapping'].items():
            text = text.replace(old_char, new_char)

        # 处理通假字（需要语境，这里简单处理）
        tongjia_map = {
            '蚤': '早',     # 蚤起 -> 早起
            '衡': '横',     # 衡络 -> 横络
            '罢': '疲',     # 罢极 -> 疲极
            '采': '採',     # 采药 -> 採药
            '后': '後',     # 后世 -> 後世
            '叶': '葉',     # 叶子 -> 葉子
            '药': '藥',     # 药材 -> 藥材
            '证': '證',     # 证候 -> 證候
            '脉': '脈',     # 脉象 -> 脈象
            '脏': '臟',     # 脏腑 -> 臟腑
            '气': '氣',     # 气血 -> 氣血
            '经': '經',     # 经络 -> 經絡
        }

        # 注意：通假字处理需要更智能，这里只是示例
        for tongjia, benzi in tongjia_map.items():
            pattern = r'(?<![a-zA-Z0-9])' + re.escape(tongjia) + r'(?![a-zA-Z0-9])'
            text = re.sub(pattern, benzi, text)

        return text

    def standardize_terms(self, text: str) -> str:
        """中医术语标准化"""
        for old_term, new_term in self.rules['term_standardization'].items():
            # 使用单词边界匹配，避免误替换
            pattern = r'(?<![a-zA-Z0-9])' + re.escape(old_term) + r'(?![a-zA-Z0-9])'
            text = re.sub(pattern, new_term, text)

        return text

    def extract_structured_info(self, text: str,
                              book_info: Optional[Dict] = None) -> Dict:
        """从古籍文本中提取结构化信息"""
        structured_data = {
            'formulas': [],
            'herbs': [],
            'symptoms': [],
            'principles': [],
            'diagnosis_patterns': [],
            'concepts': [],
            'extractions': {
                'total_formulas': 0,
                'total_herbs': 0,
                'total_symptoms': 0,
                'total_concepts': 0,
            }
        }

        lines = text.split('\n')

        i = 0
        while i < len(lines):
            line = lines[i].strip()

            # 检测方剂
            if self.patterns['formula_start'].search(line):
                formula = self.extract_formula(lines, i)
                if formula:
                    structured_data['formulas'].append(formula)
                    structured_data['extractions']['total_formulas'] += 1
                    i += 10  # 跳过方剂相关行
                    continue

            # 检测中药
            elif self.patterns['herb_start'].search(line):
                herb = self.extract_herb(lines, i)
                if herb:
                    structured_data['herbs'].append(herb)
                    structured_data['extractions']['total_herbs'] += 1
                    i += 5  # 跳过中药相关行
                    continue

            # 检测证候描述
            elif '脉' in line or '舌' in line or '症' in line or '证' in line:
                symptom = self.extract_symptom(line)
                if symptom:
                    structured_data['symptoms'].append(symptom)
                    structured_data['extractions']['total_symptoms'] += 1

            # 提取概念
            concepts = self.extract_concepts(line)
            if concepts:
                structured_data['concepts'].extend(concepts)
                structured_data['extractions']['total_concepts'] += len(concepts)

            i += 1

        return structured_data

    def extract_formula(self, lines: List[str], start_idx: int) -> Optional[Dict]:
        """提取方剂信息"""
        formula = {
            'name': '',
            'composition': '',
            'dosage': '',
            'indication': '',
            'usage': '',
            'source': '',
            'chapter': '',
            'confidence': 0.0,
        }

        # 查找后续几行
        for i in range(start_idx, min(start_idx + 15, len(lines))):
            line = lines[i].strip()

            if '【方名】' in line:
                formula['name'] = line.replace('【方名】', '').strip()
                formula['confidence'] += 0.3
            elif '【组成】' in line:
                formula['composition'] = line.replace('【组成】', '').strip()
                formula['confidence'] += 0.3
            elif '【用法】' in line:
                formula['usage'] = line.replace('【用法】', '').strip()
                formula['confidence'] += 0.2
            elif '【主治】' in line:
                formula['indication'] = line.replace('【主治】', '').strip()
                formula['confidence'] += 0.2
            elif '【用量】' in line:
                formula['dosage'] = line.replace('【用量】', '').strip()
                formula['confidence'] += 0.2

        # 如果置信度太低，认为不是有效方剂
        if formula['confidence'] < 0.3:
            return None

        return formula if formula['name'] else None

    def extract_herb(self, lines: List[str], start_idx: int) -> Optional[Dict]:
        """提取中药信息"""
        herb = {
            'name': '',
            'properties': '',
            'dosage': '',
            'function': '',
            'source': '',
            'confidence': 0.0,
        }

        # 简单实现
        for i in range(start_idx, min(start_idx + 5, len(lines))):
            line = lines[i].strip()

            if '【药名】' in line:
                herb['name'] = line.replace('【药名】', '').strip()
                herb['confidence'] += 0.4
            elif '【性味】' in line:
                herb['properties'] = line.replace('【性味】', '').strip()
                herb['confidence'] += 0.3
            elif '【用量】' in line:
                herb['dosage'] = line.replace('【用量】', '').strip()
                herb['confidence'] += 0.3

        return herb if herb['confidence'] > 0.3 else None

    def extract_symptom(self, line: str) -> Optional[Dict]:
        """提取症状信息"""
        # 简单匹配症状描述
        symptom_patterns = [
            r'主症(.+)',
            r'症状(.+)',
            r'见(.+)',
            r'出现(.+)',
            r'表现为(.+)',
            r'证见(.+)',
        ]

        for pattern in symptom_patterns:
            match = re.search(pattern, line)
            if match:
                return {
                    'description': match.group(1).strip(),
                    'type': 'symptom',
                    'confidence': 0.7,
                }

        # 匹配舌象
        tongue_match = self.patterns['tongue_description'].search(line)
        if tongue_match:
            return {
                'description': tongue_match.group(0),
                'type': 'tongue',
                'confidence': 0.8,
            }

        # 匹配脉象
        pulse_match = self.patterns['pulse_description'].search(line)
        if pulse_match:
            return {
                'description': pulse_match.group(0),
                'type': 'pulse',
                'confidence': 0.8,
            }

        return None

    def extract_concepts(self, line: str) -> List[Dict]:
        """提取中医概念"""
        concepts = []

        # 查找核心概念
        for term, full_term in self.concept_dictionary.items():
            if term in line:
                concepts.append({
                    'term': term,
                    'full_term': full_term,
                    'context': line[:100] + '...' if len(line) > 100 else line,
                    'confidence': 0.7,
                })

        # 查找方剂名
        for formula_name, aliases in self.rules['formula_aliases'].items():
            if formula_name in line:
                concepts.append({
                    'term': formula_name,
                    'full_term': formula_name + '（方剂）',
                    'context': line,
                    'confidence': 0.9,
                })

        return concepts

    def add_learning_tags(self, text: str, structured_data: Dict) -> str:
        """为教学目的添加标签"""
        tagged_text = text

        # 添加难度标签
        difficulty = self.assess_difficulty(text)
        tagged_text = f"<!-- 难度级别: {difficulty} -->\n{tagged_text}"

        # 添加学习要点
        if structured_data['formulas']:
            formulas_list = ', '.join([f['name'] for f in structured_data['formulas'] if f['name']])
            if formulas_list:
                tagged_text = f"<!-- 本章方剂: {formulas_list} -->\n{tagged_text}"

        # 添加关键概念
        if structured_data['concepts']:
            concepts = list(set([c['term'] for c in structured_data['concepts']]))
            if concepts:
                concepts_str = ', '.join(concepts[:5])  # 取前5个
                tagged_text = f"<!-- 关键概念: {concepts_str} -->\n{tagged_text}"

        # 添加结构化数据摘要
        summary = {
            'formulas': len(structured_data['formulas']),
            'herbs': len(structured_data['herbs']),
            'symptoms': len(structured_data['symptoms']),
            'concepts': len(structured_data['concepts']),
        }

        summary_str = f"formulas:{summary['formulas']}, herbs:{summary['herbs']}, symptoms:{summary['symptoms']}, concepts:{summary['concepts']}"
        tagged_text = f"<!-- 数据统计: {summary_str} -->\n{tagged_text}"

        return tagged_text

    def assess_difficulty(self, text: str) -> str:
        """评估文本难度"""
        # 基于文言文比例评估
        classical_patterns = [
            '之', '乎', '者', '也', '矣', '焉', '哉',  # 文言虚词
            '曰', '云', '谓', '对曰',                   # 文言对话词
            '夫', '盖', '惟', '故',                     # 文言发语词
        ]

        classical_count = sum(text.count(pattern) for pattern in classical_patterns)
        total_words = len(text)

        if total_words == 0:
            return '未知'

        ratio = classical_count / (total_words / 100)  # 每百字文言词数

        if ratio > 15:
            return '高（文言文为主）'
        elif ratio > 8:
            return '中（半文言）'
        else:
            return '低（白话文为主）'

    def save_cleaned_data(self, book_name: str, chapter_data: Dict,
                         output_dir: Path) -> Dict:
        """保存清洗后的数据"""
        # 创建输出目录
        cleaned_dir = output_dir / 'cleaned'
        cleaned_dir.mkdir(exist_ok=True)

        structured_dir = output_dir / 'structured'
        structured_dir.mkdir(exist_ok=True)

        # 生成文件ID
        chapter_id = hashlib.md5(f"{book_name}_{chapter_data['title']}".encode()).hexdigest()[:12]

        # 保存清洗后的文本
        cleaned_file = cleaned_dir / f"{book_name}_{chapter_id}.md"
        with open(cleaned_file, 'w', encoding='utf-8') as f:
            f.write(chapter_data['cleaned_content'])

        # 保存结构化数据
        structured_file = structured_dir / f"{book_name}_{chapter_id}.json"
        with open(structured_file, 'w', encoding='utf-8') as f:
            json.dump(chapter_data['structured_data'], f, ensure_ascii=False, indent=2)

        # 构建元数据
        metadata = {
            'id': chapter_id,
            'book': book_name,
            'title': chapter_data['title'],
            'url': chapter_data.get('url', ''),
            'word_count': len(chapter_data['cleaned_content'].split()),
            'char_count': len(chapter_data['cleaned_content']),
            'has_formulas': len(chapter_data['structured_data'].get('formulas', [])) > 0,
            'has_herbs': len(chapter_data['structured_data'].get('herbs', [])) > 0,
            'has_symptoms': len(chapter_data['structured_data'].get('symptoms', [])) > 0,
            'has_concepts': len(chapter_data['structured_data'].get('concepts', [])) > 0,
            'difficulty': self.assess_difficulty(chapter_data['cleaned_content']),
            'cleaned_file': str(cleaned_file.relative_to(output_dir)),
            'structured_file': str(structured_file.relative_to(output_dir)),
            'processing_date': datetime.now().isoformat(),
        }

        return metadata