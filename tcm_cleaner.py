# import os
# import re
# import json
# from opencc import OpenCC

# class TCMCleaner:
#     def __init__(self, config_path='books_config.json'):
#         with open(config_path, 'r', encoding='utf-8') as f:
#             self.config = json.load(f)
        
#         self.raw_dir = self.config['settings']['output_dir']
#         self.clean_dir = self.config['settings']['clean_dir']
#         self.cc = OpenCC('t2s')
        
#         if not os.path.exists(self.clean_dir):
#             os.makedirs(self.clean_dir)

#     def clean_text(self, text):
#         lines = text.split('\n')
#         cleaned_lines = []
        
#         # 1. 垃圾关键词列表（只要行内包含这些词，整行删掉）
#         # 针对你提供的截图进行了扩充
#         blacklist_keywords = [
#             "Chinese Text Project", "ctext.org", "Library Resources", 
#             "Dictionary", "Wiki", "Log in", "Sign up", 
#             "相关讨论", "电子图书馆", "显/隐标点", "本段",
#             "显示各种版本", "URN:ctp", "本原典底本", 
#             "严禁使用自动下载", "Do not click this link",
#             "沪ICP备", "四部丛刊", "影印本"
#         ]

#         # 2. 截断关键词（一旦遇到这些词，说明正文结束了，后面全是废话）
#         cutoff_keywords = [
#             "喜欢我们的网站", 
#             "版权2006", 
#             "版权所有", 
#             "若有任何意见"
#         ]

#         for line in lines:
#             line = line.strip()
            
#             # 跳过空行
#             if not line:
#                 continue
            
#             # --- 截断逻辑 ---
#             # 如果这一行包含截断关键词，直接停止处理该文件剩余部分
#             if any(k in line for k in cutoff_keywords):
#                 break 

#             # --- 过滤逻辑 ---
#             # 如果包含黑名单词汇，跳过这一行
#             if any(k in line for k in blacklist_keywords):
#                 continue
            
#             # 过滤单独的干扰符号
#             if line in ["▶", "▼", "[", "]", "urn"]:
#                 continue

#             # 过滤看起来像网址或ID的短行
#             if "http" in line or "ctp:" in line:
#                 continue

#             # --- 繁简转换 ---
#             converted_line = self.cc.convert(line)
#             cleaned_lines.append(converted_line)
            
#         return "\n".join(cleaned_lines)

#     def process_book(self, book_title):
#         book_path = os.path.join(self.raw_dir, book_title)
#         if not os.path.exists(book_path):
#             print(f"⚠️ 未找到原始数据文件夹: {book_path}")
#             return

#         print(f"🧹 正在清洗并合并: {book_title} ...")
        
#         files = sorted([f for f in os.listdir(book_path) if f.endswith('.txt')])
        
#         full_content = []
#         full_content.append(f"《{book_title}》\n整理时间: {os.path.basename(self.clean_dir)}\n" + "="*30 + "\n")

#         for filename in files:
#             file_path = os.path.join(book_path, filename)
#             with open(file_path, 'r', encoding='utf-8') as f:
#                 raw_content = f.read()
                
#                 parts = raw_content.split("-" * 20, 1)
#                 body = parts[1] if len(parts) > 1 else raw_content
                
#                 chapter_title = filename.split('_', 1)[1].replace('.txt', '')
                
#                 # 调用核心清洗函数
#                 clean_body = self.clean_text(body)
                
#                 # 只有当清洗后还有内容时才写入，避免空章节
#                 if clean_body.strip():
#                     full_content.append(f"\n\n### {chapter_title}\n" + "-"*10)
#                     full_content.append(clean_body)

#         output_file = os.path.join(self.clean_dir, f"{book_title}_完整清洗版.txt")
#         with open(output_file, 'w', encoding='utf-8') as f:
#             f.write("\n".join(full_content))
        
#         print(f"✅ 已保存至: {output_file}")

#     def run(self):
#         for book in self.config['books']:
#             self.process_book(book['title'])

# if __name__ == "__main__":
#     cleaner = TCMCleaner()
#     cleaner.run()


import os
import re
import json
from opencc import OpenCC

class TCMCleaner:
    def __init__(self, config_path='books_config.json'):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.raw_dir = self.config['settings']['output_dir']
        self.clean_dir = self.config['settings']['clean_dir']
        self.cc = OpenCC('t2s')
        
        if not os.path.exists(self.clean_dir):
            os.makedirs(self.clean_dir)

    def is_garbage_line(self, line):
        """
        智能判断一行是否为垃圾信息
        """
        line = line.strip()
        
        # 1. 包含面包屑导航符号 "->"
        if "->" in line:
            return True
            
        # 2. 包含明显的功能性词汇 (精确匹配或部分匹配)
        garbage_phrases = [
            "全文检索", "高级检索", "讨论区", "电子图书馆", "简体字版",
            "显示全部", "显示各种版本", "相关原典", "多媒体项目", 
            "本原典底本", "影印本", "钦定四库全书", "四部丛刊",
            "伤寒论集注", "伤寒论直解", # 排除这些侧边栏推荐书目
            "URN:", "ctp:", "版权所有", "ICP备", "自动下载",
            "Do not click", "Login", "Sign up"
        ]
        if any(phrase in line for phrase in garbage_phrases):
            return True

        # 3. 纯数字列表项 (比如侧边栏的 "1.", "2." 但后面跟的是书名而非正文)
        # 这里比较激进：如果一行以数字开头，但后面跟着的是"伤寒论"等书名，删掉
        if re.match(r'^\d+\.?\s*(伤寒论|辨.*并治|平脉法)', line):
            # 注意：这里需要小心，不要删掉正文里的条文。
            # 伤寒论正文通常是 "太阳之为病..."，不会以 "1. " 开头（ctext原文很少带序号）
            # 侧边栏通常是 "1. 辨脉法"
            return False # 暂时保守一点，交给后面的逻辑

        return False

    def clean_text(self, text):
        lines = text.split('\n')
        cleaned_lines = []
        
        # 状态标记：是否已经进入正文区域
        # 很多垃圾信息集中在头部
        
        for line in lines:
            line = line.strip()
            if not line: continue
            
            # 使用上面的垃圾行判断
            if self.is_garbage_line(line):
                continue

            # 过滤掉纯粹的导航栏（比如只有一两个字，或者是网址）
            if len(line) < 2 and not re.match(r'[\u4e00-\u9fa5]', line):
                continue
            
            if "http://" in line or "https://" in line:
                continue

            # 繁简转换
            converted = self.cc.convert(line)
            cleaned_lines.append(converted)
            
        return "\n".join(cleaned_lines)

    def process_book(self, book_title):
        book_path = os.path.join(self.raw_dir, book_title)
        if not os.path.exists(book_path): return

        print(f"🧹 清洗: {book_title}")
        files = sorted([f for f in os.listdir(book_path) if f.endswith('.txt')])
        
        full_content = []
        full_content.append(f"《{book_title}》\n" + "="*30 + "\n")

        for filename in files:
            file_path = os.path.join(book_path, filename)
            with open(file_path, 'r', encoding='utf-8') as f:
                raw_content = f.read()
                
                # 分离 header
                parts = raw_content.split("-" * 20, 1)
                body = parts[1] if len(parts) > 1 else raw_content
                chapter_title = filename.split('_', 1)[1].replace('.txt', '')

                # 清洗
                clean_body = self.clean_text(body)
                
                # 只有当内容看起来像正文时才写入
                # (防止把只包含 "相关讨论" 的空章节写进去)
                if len(clean_body) > 10: 
                    full_content.append(f"\n\n### {chapter_title}\n" + "-"*10)
                    full_content.append(clean_body)

        output_file = os.path.join(self.clean_dir, f"{book_title}_完整清洗版.txt")
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("\n".join(full_content))
        print(f"✅ 完成: {output_file}")

    def run(self):
        for book in self.config['books']:
            self.process_book(book['title'])

if __name__ == "__main__":
    cleaner = TCMCleaner()
    cleaner.run()