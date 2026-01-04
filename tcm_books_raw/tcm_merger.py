import os
import json

class TCMMerger:
    def __init__(self, config_path='books_config.json'):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        self.raw_dir = self.config['settings']['output_dir']
        # 输出目录保持不变，还是叫 cleaned 或 merged 都可以
        self.output_dir = "tcm_books_final"
        
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def merge_book(self, book_title):
        book_path = os.path.join(self.raw_dir, book_title)
        if not os.path.exists(book_path):
            return

        print(f"📚 正在合并: {book_title} ...")
        
        # 按文件名排序 (001, 002...)
        files = sorted([f for f in os.listdir(book_path) if f.endswith('.txt')])
        
        full_content = []
        # 书名头
        full_content.append(f"《{book_title}》\n" + "="*30 + "\n\n")

        for filename in files:
            file_path = os.path.join(book_path, filename)
            
            with open(file_path, 'r', encoding='utf-8') as f:
                # 读取所有行
                lines = f.readlines()
                
                # --- 关键步骤：去掉爬虫留下的元数据头 ---
                # 我们的爬虫会在前3行写入 TITLE, URL 和 分割线
                # 所以我们从第4行开始读取内容 (index 3)
                # 也可以通过判断内容来决定
                
                real_content = []
                start_collecting = False
                
                for line in lines:
                    # 如果遇到分割线 "----"，说明下一行开始是正文
                    if "--------------------" in line:
                        start_collecting = True
                        continue
                    
                    if start_collecting:
                        # 去掉多余的空行，只保留必要的
                        stripped = line.rstrip()
                        if stripped:
                            real_content.append(stripped)
                
                # 获取章节名 (从文件名里提取: 022_章节名.txt)
                chapter_name = filename.split('_', 1)[1].replace('.txt', '')
                
                # 写入章节标题
                full_content.append(f"\n\n### {chapter_name}\n" + "-"*10)
                # 写入正文
                full_content.append("\n".join(real_content))

        # 保存为一本完整的书
        output_file = os.path.join(self.output_dir, f"{book_title}.txt")
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("\n".join(full_content))
            
        print(f"✅ 合并完成！已保存为: {output_file}")

    def run(self):
        for book in self.config['books']:
            self.merge_book(book['title'])

if __name__ == "__main__":
    merger = TCMMerger()
    merger.run()