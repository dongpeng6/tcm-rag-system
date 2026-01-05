# GitHub 仓库创建指南

## 🚀 创建GitHub仓库

### 1. 在GitHub上创建新仓库

1. 登录到 [GitHub.com](https://github.com)
2. 点击右上角的 **"+"** 按钮
3. 选择 **"New repository"**
4. 填写仓库信息：
   - **Repository name**: `tcm-rag-system` (或你喜欢的名字)
   - **Description**: `AI中医导师 - 基于古籍的增强版RAG系统`
   - **Public** 或 **Private** (根据你的需求选择)
   - **不要勾选** "Add a README file" (我们已经有了)
   - **不要勾选** "Add .gitignore" (我们也已经创建了)
   - **不要勾选** "Choose a license" (暂时不需要)

5. 点击 **"Create repository"**

### 2. 设置远程仓库并推送代码

创建仓库后，GitHub会显示一个页面，复制仓库的URL（类似于 `https://github.com/你的用户名/tcm-rag-system.git`），然后运行以下命令：

```bash
# 在你的项目目录中运行
cd c:\RAG\fastapi_rag

# 添加远程仓库（替换为你的实际仓库URL）
git remote add origin https://github.com/你的用户名/tcm-rag-system.git

# 推送代码到GitHub
git branch -M main
git push -u origin main
```

### 3. 验证推送成功

推送成功后，你可以在GitHub上看到：
- ✅ 所有项目文件
- ✅ README.md 显示项目介绍
- ✅ 完整的代码结构
- ✅ 提交历史记录

## 📋 推荐的仓库设置

### 仓库名称建议
- `tcm-rag-system` - 中医RAG系统
- `ai-tcm-tutor` - AI中医导师
- `tcm-knowledge-rag` - 中医知识RAG
- `enhanced-tcm-rag` - 增强版中医RAG

### 仓库描述
```
基于中医经典古籍的智能学习系统，采用先进的RAG（检索增强生成）技术，包含混合检索、BGE重排序、查询扩展等功能。
```

### 标签建议
```
ai, rag, tcm, traditional-chinese-medicine, streamlit, chromadb, nlp, retrieval, llm, chinese-medicine
```

## 🔧 如果遇到问题

### 1. 认证问题
如果推送时提示认证失败：
- 使用GitHub Personal Access Token而不是密码
- 或者使用SSH密钥认证

### 2. 文件大小问题
如果某些文件太大：
- 检查 `.gitignore` 是否正确排除了大文件
- 大文件（如模型、数据库）不应该提交到git

### 3. 推送被拒绝
如果提示 "Updates were rejected"：
```bash
git pull origin main --rebase
git push origin main
```

## 📝 后续步骤

推送成功后，你可以：

1. **添加Releases**: 为重要版本创建发布
2. **设置GitHub Pages**: 如果需要部署演示
3. **添加Issues模板**: 方便用户报告问题
4. **配置分支保护**: 保护主分支
5. **添加贡献者**: 如果多人协作开发

## 🎯 项目亮点

在你的GitHub仓库中，这些特性会让项目更突出：

- ⭐ **技术先进性**: 混合检索 + BGE重排序
- 📚 **实用价值**: 中医学习辅助工具
- 🛠️ **完整生态**: 包含评估、测试、文档
- 🚀 **易于使用**: 详细的使用指南和故障排除
- 📈 **性能优化**: 实时监控和可配置参数

---

完成这些步骤后，你的项目就会成功推送到GitHub并可供其他人使用了！
