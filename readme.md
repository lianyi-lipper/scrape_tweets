# Twitter 存档工具集scrape_tweets

一套完整的Twitter数据抓取、翻译、媒体下载和导出工具集。

##  功能概述

-  **推文抓取** - 自动抓取指定用户的所有推文
- **智能翻译** - 集成百度翻译API，支持翻译
-  **媒体下载** - 批量下载推文中的图片和视频
-  **多格式导出** - 支持Markdown和HTML格式导出
-  **断点续传** - 支持任务中断后继续执行
-  **错误处理** - 完善的错误重试和日志记录机制

## 安装依赖

```bash
# 安装Python依赖
pip install requests twikit tqdm

# 安装gallery-dl（用于媒体下载）
pip install gallery-dl
```

## 文件结构

```
scrape_tweets/
├── scraping/
│   ├── scrape_tweets.py          # 主抓取脚本
│   └── sort_tweets.py            # 数据排序
├── translation/
│   ├── translate_tweets.py       # 首次翻译
│   ├── retranslate_failed.py     # 失败重翻
│   └── final_retry_translation.py # 最终重试
├── media/
│   ├── download_media.py         # 首次下载
│   ├── download_media_retry.py   # 下载重试
│   └── retry_mismatched_downloads.py   # 不匹配重试
├── export/
│   ├── jsonl_to_markdown.py      # Markdown导出
│   └── generate_html.py          # HTML导出
└── utils/
    └── proxy_tester.py           # 代理测试
```

## 使用流程

### 步骤1：准备工作

#### 1.1 获取Twitter Cookies
1. 登录Twitter网页版
2. 使用浏览器开发者工具导出cookies为Netscape格式
3. 保存为 `cookies.txt` 文件

#### 1.2 配置百度翻译API
1. 注册百度翻译开放平台账号
2. 获取APP ID和密钥
3. 在翻译脚本中配置认证信息

#### 1.3 测试网络连接（可选）
```bash
python utils/proxy_tester.py   
```

### 步骤2：抓取推文数据

```bash
# 编辑 scrape_tweets.py 中的目标用户名
TARGET_USERNAME = '目标用户名'

# 运行抓取脚本
python scrape_tweets.py
```

**输出文件：** `用户名_all_tweets_archive.jsonl`

### 步骤3：数据排序

```bash
python scraping/sort_tweets.py
```

**输出文件：** `all_tweets_archive_sorted.jsonl`

### 步骤4：下载媒体文件

```bash
# 首次下载
python media/download_media.py

# 重试失败的下载
python media/media/download_media_retry.py

# 处理媒体数量不匹配
python media/retry_media_mismatch.py
```

**输出目录：** `downloads_from_jsonl`

### 步骤5：翻译推文内容

```bash
# 首次翻译
python translation/translate_tweets.py

# 处理首次翻译失败
python translation/retranslate_failed.py

# 最终重试顽固失败项
python translation/final_retry_translation.py
```

**最终输出：** `all_tweets_archive_final_corrected.jsonl`

### 步骤6：生成最终存档

```bash
# 生成Markdown格式
python export/jsonl_to_markdown.py

# 生成HTML格式
python export/generate_html.py
```

## 配置说明

### 主要配置文件

在每个脚本的顶部都有配置区域，需要根据实际情况修改：

```python
# --- 配置区域 ---
APP_ID = '你的百度翻译APP ID'
SECRET_KEY = '你的百度翻译密钥'
TARGET_USERNAME = '要抓取的用户名'
COOKIES_FILE = 'cookies.txt'
# --- 配置结束 ---
```

### 重要配置项

- **抓取配置**：起始日期、时间窗口、暂停间隔
- **翻译配置**：API延迟、重试策略
- **下载配置**：下载目录、重试次数、休息时间
- **导出配置**：文件大小限制、输出格式

## 故障排除

### 常见问题

1. **抓取失败**
   - 检查cookies文件是否有效
   - 确认目标用户名正确
   - 检查网络连接和代理设置

2. **翻译失败**
   - 验证百度翻译API配置
   - 检查API调用额度
   - 查看错误日志文件

3. **媒体下载失败**
   - 确认gallery-dl已安装
   - 检查cookies文件有效性
   - 查看失败日志进行重试

### 日志文件

- `translation_errors.txt` - 翻译错误记录
- `failed_downloads.txt` - 下载失败记录
- `media_mismatch_log.txt` - 媒体不匹配记录
- 各脚本的进度文件

## 注意事项

1. **遵守服务条款**：使用工具时请遵守Twitter和百度翻译的服务条款
2. **速率限制**：工具已内置延迟机制，避免触发API限制
3. **数据备份**：建议定期备份重要的数据文件
4. **网络稳定**：长时间运行需要稳定的网络连接
5. **存储空间**：确保有足够的磁盘空间存储媒体文件
