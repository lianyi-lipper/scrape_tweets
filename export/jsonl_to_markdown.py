import json
import os
from datetime import datetime, timedelta, timezone

# --- 配置 ---
# 【重要】确保这里使用的是最终修正后的文件名！
JSONL_FILE = 'all_tweets_archive_final_corrected.jsonl'
MEDIA_FOLDER = 'downloads_from_jsonl'
BASE_OUTPUT_FILENAME = 'tweets_archive'
MARKDOWN_EXT = '.md'
MISMATCH_LOG_FILE = 'media_mismatch_log.txt'
# 您可以将文件大小限制改回 2MB 或任何您需要的值
MAX_FILE_SIZE_MB = 1
# --- 配置结束 ---

MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

def format_datetime_to_cst(date_str):
    """将Twitter的UTC日期字符串转换为北京时间 (CST) 的本地化格式。"""
    try:
        weekday_map = {'Mon':'星期一','Tue':'星期二','Wed':'星期三','Thu':'星期四','Fri':'星期五','Sat':'星期六','Sun':'星期日'}
        utc_dt = datetime.strptime(date_str, '%a %b %d %H:%M:%S %z %Y')
        cst_dt = utc_dt.astimezone(timezone(timedelta(hours=8)))
        weekday_en = cst_dt.strftime('%a')
        return cst_dt.strftime(f'%Y年%m月%d日 {weekday_map.get(weekday_en, "")} %H:%M:%S')
    except (ValueError, TypeError):
        return date_str

def scan_media_folder(folder_path):
    """扫描媒体文件夹并按推文ID分组。"""
    from collections import defaultdict
    media_map = defaultdict(list)
    if not os.path.isdir(folder_path):
        print(f"警告：找不到媒体文件夹 '{folder_path}'。")
        return media_map
    print(f"正在扫描媒体文件夹 '{folder_path}'...")
    for filename in os.listdir(folder_path):
        parts = filename.split('_')
        if len(parts) >= 2 and parts[0].isdigit():
            tweet_id = parts[0]
            media_map[tweet_id].append(filename)
    for tweet_id in media_map:
        media_map[tweet_id].sort()
    print(f"扫描完成，找到了 {len(media_map)} 个推文的媒体文件。")
    return media_map

def format_tweet_as_markdown(tweet, media_files_map):
    """将单个推文对象格式化为Markdown字符串，同时展示原文和译文。"""
    tweet_id = tweet.get('id', 'N/A')
    user_info = tweet.get('user', {})
    display_name = user_info.get('displayname', 'N/A')
    username = user_info.get('username', 'N/A')
    date = format_datetime_to_cst(tweet.get('date', 'N/A'))
    url = tweet.get('url', '#')
    
    original_content = tweet.get('rawContent', '')
    translated_content = tweet.get('translatedContent', '')

    stats_line = f"💬 {tweet.get('replyCount', 0)} 🔁 {tweet.get('retweetCount', 0)} ❤️ {tweet.get('likeCount', 0)} ❞ {tweet.get('quoteCount', 0)}"

    actual_media_files = media_files_map.get(tweet_id, [])

    # 【核心修改】初始化要清理的文本变量
    cleaned_original = original_content
    cleaned_translated = translated_content

    if actual_media_files:
        media_in_json = tweet.get('media', [])
        for media_item in media_in_json:
            tco_url = media_item.get('url')
            if tco_url:
                # 同时从原文和译文中移除短链接
                cleaned_original = cleaned_original.replace(tco_url, '')
                cleaned_translated = cleaned_translated.replace(tco_url, '')
    
    # 移除清理后可能产生的多余空格
    cleaned_original = cleaned_original.strip()
    cleaned_translated = cleaned_translated.strip()

    # 构建Markdown块
    md_parts = []
    md_parts.append(f"## {display_name} (@{username})")
    md_parts.append(f"*{date}*\n")
    
    # 使用清理后的文本变量来构建显示内容
    if cleaned_translated:
        md_parts.append(f"> {cleaned_translated}\n")
        if cleaned_original:
             md_parts.append(f">\n> *原文: {cleaned_original}*\n")
    elif cleaned_original:
        md_parts.append(f"> {cleaned_original}\n")

    if actual_media_files:
        md_parts.append("媒体文件：\n")
        for media_file in actual_media_files:
            file_path = f"{MEDIA_FOLDER}/{media_file}"
            if media_file.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
                md_parts.append(f"![{media_file}]({file_path})")
            elif media_file.lower().endswith(('.mp4', '.mov', '.webm')):
                md_parts.append(f'<video src="{file_path}" controls style="max-width: 500px;"></video>')
            else:
                md_parts.append(f"[未知媒体文件: {media_file}]({file_path})")
        md_parts.append("")

    md_parts.append(f"{stats_line}\n")
    md_parts.append(f"[查看原文]({url})\n")
    md_parts.append("---\n")
    
    return "\n".join(md_parts)


def process_tweets():
    """主处理函数，负责读取、分块和写入。"""
    if not os.path.exists(JSONL_FILE):
        print(f"错误：找不到JSONL文件 '{JSONL_FILE}'。请确保文件在当前目录下。")
        return

    media_files_map = scan_media_folder(MEDIA_FOLDER)
    mismatched_count = 0
    generated_md_files = []
    
    def open_new_md_file(chunk_index):
        filename = f"{BASE_OUTPUT_FILENAME}_part_{chunk_index}{MARKDOWN_EXT}"
        print(f"创建新文件块: '{filename}'")
        f = open(filename, 'w', encoding='utf-8')
        f.write(f'# 推文存档 (Part {chunk_index})\n\n')
        generated_md_files.append(filename)
        return f

    file_chunk_index = 1
    current_md_file = open_new_md_file(file_chunk_index)

    try:
        with open(JSONL_FILE, 'r', encoding='utf-8') as f_jsonl, \
             open(MISMATCH_LOG_FILE, 'w', encoding='utf-8') as f_log:

            print(f"正在处理推文并生成Markdown文件...")
            print(f"文件大小上限设置为 {MAX_FILE_SIZE_MB} MB。")
            f_log.write('--- 媒体文件数量不匹配记录 ---\n\n')

            for line in f_jsonl:
                try:
                    tweet = json.loads(line)
                except json.JSONDecodeError:
                    continue

                markdown_chunk = format_tweet_as_markdown(tweet, media_files_map)
                content_bytes = markdown_chunk.encode('utf-8')
                
                if current_md_file.tell() > 0 and (current_md_file.tell() + len(content_bytes)) > MAX_FILE_SIZE_BYTES:
                    current_md_file.close()
                    file_chunk_index += 1
                    current_md_file = open_new_md_file(file_chunk_index)
                
                current_md_file.write(markdown_chunk + "\n")
                
                tweet_id = tweet.get('id')
                if tweet_id:
                    expected_media_count = len(tweet.get('media', []))
                    actual_media_count = len(media_files_map.get(tweet_id, []))
                    if expected_media_count != actual_media_count:
                        mismatched_count += 1
                        f_log.write(
                            f"推文ID: {tweet_id}\n链接: {tweet.get('url', '#')}\n"
                            f"不匹配详情: JSON记录 {expected_media_count} 个媒体, 文件夹中找到 {actual_media_count} 个。\n\n"
                        )
    finally:
        if current_md_file and not current_md_file.closed:
            current_md_file.close()

    print("\n--- 处理完成！ ---\n")
    print("✅ 生成的Markdown文件列表:")
    for filename in generated_md_files:
        print(f"   - {filename}")
    
    if mismatched_count > 0:
        print(f"\n⚠️ 发现 {mismatched_count} 条推文的媒体文件数量不匹配，详情请查看 '{MISMATCH_LOG_FILE}'。")
    else:
        print(f"\n✅ 所有推文的媒体文件数量均匹配。")

if __name__ == '__main__':
    process_tweets()
