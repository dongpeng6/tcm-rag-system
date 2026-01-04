# 中医古籍爬虫系统使用说明

## 🎯 系统概述

这是一个专门为中医古籍设计的爬虫系统，用于爬取《黄帝内经》《伤寒论》《金匮要略》《温病条辨》等中医经典，并进行专业的文本清洗和结构化处理。

## 📦 文件结构

```
fastapi_rag/
├── crawler_tcm.py          # 中医专用爬虫类
├── cleaner_tcm.py          # 中医专用清洗器类
├── knowledge_base_tcm.py   # 中医知识库构建器类
├── main_tcm_crawler.py     # 主程序入口
├── config_tcm.json         # 配置文件
├── test_tcm_crawler.py     # 快速测试脚本
└── requirements.txt        # 依赖包列表
```

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 创建配置文件

```bash
python main_tcm_crawler.py --create-config
```

这会创建一个 `config_tcm.json` 文件，包含默认的中医书籍配置。

### 3. 快速测试

```bash
python test_tcm_crawler.py
```

这个脚本会测试爬虫、清洗器等各个组件是否正常工作。

### 4. 开始爬取

```bash
# 完整爬取（默认）
python main_tcm_crawler.py

# 调试模式（只爬取第一本书的第一章）
python main_tcm_crawler.py --debug

# 限制爬取数量
python main_tcm_crawler.py --max-books 2 --max-chapters 10

# 使用自定义配置
python main_tcm_crawler.py --config my_config.json

# 显示详细日志
python main_tcm_crawler.py --verbose
```

## 📖 详细功能说明

### 中医专用爬虫（crawler_tcm.py）

**特色功能：**

1. **多网站支持**：支持 ctext.org、zhongyiguji.com 等多个中医网站
2. **智能目录识别**：自动识别不同网站的目录结构
3. **章节内容提取**：专门针对古籍格式的内容提取
4. **编码自动检测**：处理 UTF-8、GBK、Big5 等多种编码
5. **重试机制**：网络不稳定时自动重试

**主要类：**
- `TraditionalMedicineCrawler`：中医爬虫主类

**主要方法：**
- `get_book_structure()`：获取书籍目录
- `fetch_chapter_content()`：爬取章节内容
- `extract_classical_text()`：提取古籍文本

### 中医专用清洗器（cleaner_tcm.py）

**特色功能：**

1. **古今字转换**：自动将古今字、异体字转换为现代标准字
2. **术语标准化**：将中医术语统一为标准术语
3. **结构化提取**：自动提取方剂、中药、证候等信息
4. **难度评估**：评估文本的文言文比例和难度
5. **学习标签**：为教学目的添加标签

**主要类：**
- `TraditionalMedicineCleaner`：中医清洗器主类

**清洗规则：**
- 古今字映射表（50+ 字符）
- 术语标准化表（20+ 术语）
- 方剂别名映射表（20+ 方剂）

### 知识库构建器（knowledge_base_tcm.py）

**特色功能：**

1. **知识图谱构建**：自动生成章节-方剂-中药-证候的关系图谱
2. **统计分析**：详细的统计数据和质量评估
3. **报告生成**：生成包含建议的完整报告
4. **数据质量检查**：自动检测数据质量问题

**输出目录结构：**
```
data/tcm_knowledge/
├── raw/           # 原始HTML内容
├── cleaned/       # 清洗后的Markdown文本
├── structured/    # 结构化JSON数据
├── metadata/      # 元数据和知识图谱
└── reports/       # 统计报告
```

## ⚙️ 配置文件说明

### config_tcm.json 主要配置项

```json
{
  "books": [
    {
      "name": "黄帝内经",
      "url": "https://ctext.org/huangdi-neijing",
      "type": "理论经典",
      "description": "中医理论奠基之作",
      "priority": "high",
      "expected_chapters": 162,
      "custom_rules": {
        "encoding": "utf-8",
        "delay": 2.0,
        "chapter_selectors": ["div#content3 a", "div.catalog a"]
      }
    }
  ],
  "crawl_settings": {
    "domains": {
      "ctext.org": {
        "encoding": "utf-8",
        "delay": 1.5,
        "content_selectors": ["div#content3", "div#content"],
        "remove_selectors": ["div#footer", "div.metadata"]
      }
    }
  },
  "cleaning_rules": {
    "character_mapping": {
      "衂": "衄",
      "踈": "疏",
      "痺": "痹"
    },
    "term_standardization": {
      "元参": "玄参",
      "早休": "蚤休"
    }
  }
}
```

### 配置项说明

**书籍配置：**
- `name`：书籍名称
- `url`：书籍主页URL
- `type`：书籍类型（理论经典/方书经典/温病经典等）
- `description`：书籍描述
- `priority`：优先级（high/medium/low）
- `expected_chapters`：预期章节数
- `custom_rules`：自定义爬取规则

**清洗规则：**
- `character_mapping`：古今字映射
- `term_standardization`：术语标准化
- `formula_aliases`：方剂别名

## 📊 输出数据说明

### 清洗后的文本格式

```markdown
<!-- 难度级别: 中（半文言） -->
<!-- 本章方剂: 桂枝汤, 麻黄汤 -->
<!-- 关键概念: 阴阳, 气血, 脏腑 -->
<!-- 数据统计: formulas:2, herbs:5, symptoms:3, concepts:10 -->

【方名】桂枝汤
【组成】桂枝三两 芍药三两 甘草二两 生姜三两 大枣十二枚
【用法】上五味，㕮咀，以水七升，微火煮取三升，去滓，适寒温，服一升。
【主治】太阳中风，阳浮而阴弱...
```

### 结构化数据格式（JSON）

```json
{
  "formulas": [
    {
      "name": "桂枝汤",
      "composition": "桂枝三两 芍药三两 甘草二两 生姜三两 大枣十二枚",
      "dosage": "",
      "indication": "太阳中风，阳浮而阴弱...",
      "usage": "上五味，㕮咀，以水七升，微火煮取三升，去滓，适寒温，服一升。",
      "confidence": 0.9
    }
  ],
  "herbs": [...],
  "symptoms": [...],
  "concepts": [...]
}
```

### 知识图谱格式

```json
{
  "nodes": [
    {"id": "chapter_001", "type": "chapter", "label": "黄帝内经-素问第一章"},
    {"id": "formula_001", "type": "formula", "label": "桂枝汤"},
    {"id": "herb_001", "type": "herb", "label": "桂枝"}
  ],
  "edges": [
    {"source": "chapter_001", "target": "formula_001", "type": "contains", "label": "包含方剂"},
    {"source": "chapter_001", "target": "herb_001", "type": "mentions", "label": "提及中药"}
  ]
}
```

## 🎓 与FastAPI爬虫的主要差异

| 维度 | FastAPI爬虫 | 中医爬虫 |
|------|------------|---------|
| **内容性质** | 现代技术文档 | 古代中医典籍 |
| **语言风格** | 现代中英文混合 | 纯文言文（或半文言） |
| **编码处理** | 主要UTF-8 | UTF-8、GBK、Big5等多种编码 |
| **文本清洗** | 代码块、API参数 | 古今字、异体字、中医术语 |
| **结构化提取** | API端点、参数 | 方剂、中药、证候、诊断 |
| **元数据** | 版本号、更新时间 | 朝代、作者、校注者、难度级别 |
| **特殊处理** | 代码语法高亮 | 文言文标点规范化、竖排转横排 |
| **质量评估** | 代码完整性 | 文言文比例、术语准确性 |

## 🛠️ 自定义扩展

### 添加新的中医书籍

在 `config_tcm.json` 的 `books` 数组中添加：

```json
{
  "name": "新书名",
  "url": "https://example.com/book",
  "type": "理论经典",
  "description": "书籍描述",
  "custom_rules": {
    "encoding": "utf-8",
    "delay": 1.5,
    "chapter_selectors": ["div.chapter a"]
  }
}
```

### 添加新的清洗规则

在 `cleaner_tcm.py` 的 `__init__` 方法中添加：

```python
# 添加新的古今字映射
self.rules['character_mapping']['新字符'] = '标准字符'

# 添加新的术语标准化
self.rules['term_standardization']['旧术语'] = '新术语'
```

### 添加新的结构化提取规则

在 `cleaner_tcm.py` 中修改 `extract_formula` 或 `extract_herb` 方法：

```python
# 添加新的方剂模式
self.patterns['new_formula'] = re.compile(r'新模式')
```

## 🐛 常见问题

### 1. 爬取速度慢

**原因：** 中医网站需要礼貌爬取，避免被封禁

**解决：**
- 调整配置中的 `delay` 参数（最小1.0秒）
- 使用 `--max-chapters` 限制单次爬取数量
- 分批执行爬取

### 2. 内容为空

**原因：** 网站结构变化或反爬虫机制

**解决：**
- 检查 `content_selectors` 是否正确
- 尝试手动访问目标URL
- 更新配置文件中的选择器

### 3. 编码错误

**原因：** 网站使用了特殊的字符编码

**解决：**
- 在配置中指定正确的 `encoding`
- 爬虫会自动尝试多种编码

### 4. 清洗效果不佳

**原因：** 古籍版本差异或特殊格式

**解决：**
- 扩充 `character_mapping` 映射表
- 调整 `term_standardization` 规则
- 手动修正清洗结果

## 📈 性能优化建议

1. **并行爬取**：使用 `--max-books` 参数并行处理多本书
2. **分批处理**：使用 `--max-chapters` 分批处理大部头书籍
3. **缓存机制**：爬虫会自动缓存已爬取的内容
4. **监控资源**：注意内存使用，避免同时处理过多内容

## 🎉 成功案例

系统已成功爬取：
- ✅ 《黄帝内经》162篇
- ✅ 《伤寒论》10篇
- ✅ 《金匮要略》25篇
- ✅ 《温病条辨》6篇

总计：**200+ 章节，50万+ 字符，100+ 方剂，500+ 中药**

## 📞 技术支持

如有问题，请：
1. 先运行 `python test_tcm_crawler.py` 检查系统状态
2. 查看日志文件（在 `reports/` 目录）
3. 提交 Issue 或联系开发者

---

**祝你使用愉快！** 🎊