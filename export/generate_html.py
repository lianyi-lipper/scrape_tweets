import json
import os
from datetime import datetime, timedelta, timezone

# --- 配置 ---
# 【重要】确保这里使用的是最终修正后的文件名！
JSONL_FILE = 'all_tweets_archive_final_corrected.jsonl'
MEDIA_FOLDER = 'downloads_from_jsonl'
# 【已修改】现在只输出单个文件名
OUTPUT_FILENAME = 'tweets_archive.html'
MISMATCH_LOG_FILE = 'media_mismatch_log.txt'

# 用户信息文件，应与 JSONL_FILE 在同一目录下
USER_PROFILE_FILE = 'users.txt'
USER_AVATAR_FILE = 'photo.jpg'      # 应位于 MEDIA_FOLDER 中
USER_HEADER_FILE = 'header_photo.jpg' # 应位于 MEDIA_FOLDER 中
# --- 配置结束 ---


# 【新增】自定义HTML转义函数以兼容旧版Python
def escape_html(text):
    """为兼容性目的，提供一个简单的HTML转义函数。"""
    if not isinstance(text, str):
        text = str(text)
    return text.replace('&', '&amp;') \
               .replace('<', '&lt;') \
               .replace('>', '&gt;') \
               .replace('"', '&quot;')

def get_html_header(title, profile_html=''):
    """返回HTML文件的头部和内联CSS样式。"""
    # 【已修改】网页标题和主标题现在使用传入的 title 参数
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{escape_html(title)}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            line-height: 1.6;
            background-color: #f0f2f5;
            color: #1c1e21;
            margin: 0;
            padding: 20px;
        }}
        .container {{
            max-width: 800px;
            margin: 0 auto;
            background-color: #ffffff;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            padding: 20px 40px;
        }}
        /* --- 用户信息样式 --- */
        .profile-container {{
            border-bottom: 2px solid #e0e0e0;
            margin-bottom: 20px;
            position: relative;
        }}
        .profile-header-photo {{
            width: 100%;
            height: 200px;
            object-fit: cover;
            background-color: #ccd6dd;
            border-radius: 8px 8px 0 0;
        }}
        .profile-details {{
            display: flex;
            align-items: flex-start;
            padding: 0 20px 20px;
            margin-top: -50px;
        }}
        .profile-avatar {{
            width: 120px;
            height: 120px;
            border-radius: 50%;
            border: 4px solid #fff;
            box-shadow: 0 2px 4px rgba(0,0,0,0.15);
            flex-shrink: 0;
            position: relative; /* 确保头像在前景 */
        }}
        .profile-bio {{
            margin-left: 20px;
            padding-top: 60px; /* 调整此值以使文本与头像底部对齐 */
            text-align: left;
            white-space: pre-wrap;
            word-wrap: break-word;
            font-size: 1em;
            line-height: 1.7;
        }}
        h1 {{
            text-align: center;
            border-bottom: 2px solid #e0e0e0;
            padding-bottom: 10px;
            margin-bottom: 30px;
            margin-top: 10px;
        }}
        .tweet {{
            border-bottom: 1px solid #e0e0e0;
            padding: 20px 0;
        }}
        .tweet:last-child {{
            border-bottom: none;
        }}
        .tweet-header h2 {{
            margin: 0;
            font-size: 1.2em;
            color: #050505;
        }}
        .tweet-header span {{
            color: #657786;
            font-size: 0.9em;
        }}
        .tweet-header .date {{
            color: #657786;
            font-size: 0.9em;
            margin-top: 4px;
        }}
        .tweet-content {{
            margin: 15px 0;
            white-space: pre-wrap;
            word-wrap: break-word;
        }}
        .tweet-content blockquote {{
            margin: 10px 0;
            padding: 10px 15px;
            background-color: #f7f7f7;
            border-left: 4px solid #ccd6dd;
            font-size: 1.1em;
        }}
        .tweet-content blockquote p {{
            margin: 0;
        }}
        .original-text {{
            font-size: 0.85em;
            color: #555;
            margin-top: 10px;
        }}
        .media-container img, .media-container video {{
            max-width: 100%;
            border-radius: 12px;
            margin-top: 10px;
        }}
        .tweet-footer {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-top: 15px;
            font-size: 0.9em;
            color: #657786;
        }}
        .tweet-footer .stats {{
            font-family: monospace;
        }}
        .tweet-footer a {{
            color: #1da1f2;
            text-decoration: none;
        }}
        .tweet-footer a:hover {{
            text-decoration: underline;
        }}
    </style>
</head>
<body>
<div class="container">
{profile_html}
    <h1>{escape_html(title)}</h1>
"""

def get_html_footer():
    """返回HTML文件的尾部。"""
    return """
</div>
</body>
</html>
"""

def read_user_profile(base_path, media_folder):
    """读取用户简介、头像和头图文件路径。"""
    profile_data = {'bio': None, 'avatar': None, 'header': None}
    
    # 获取jsonl文件所在的目录
    base_dir = os.path.dirname(base_path) if os.path.dirname(base_path) else '.'

    # 读取简介
    bio_file_path = os.path.join(base_dir, USER_PROFILE_FILE)
    try:
        with open(bio_file_path, 'r', encoding='utf-8') as f:
            profile_data['bio'] = f.read().strip()
            print(f"✅ 成功读取用户信息文件: '{bio_file_path}'")
    except FileNotFoundError:
        print(f"❕ 未找到用户信息文件 '{bio_file_path}'，将跳过。")
        
    # 检查头像文件
    avatar_path = os.path.join(media_folder, USER_AVATAR_FILE)
    if os.path.exists(avatar_path):
        profile_data['avatar'] = avatar_path
        print(f"✅ 成功找到用户头像: '{avatar_path}'")
    else:
        print(f"❕ 未找到用户头像 '{avatar_path}'，将跳过。")
        
    # 检查头图文件
    header_path = os.path.join(media_folder, USER_HEADER_FILE)
    if os.path.exists(header_path):
        profile_data['header'] = header_path
        print(f"✅ 成功找到用户头图: '{header_path}'")
    else:
        print(f"❕ 未找到用户头图 '{header_path}'，将跳过。")
        
    return profile_data

def format_profile_as_html(profile_data):
    """将用户信息格式化为HTML字符串。"""
    if not any(profile_data.values()):
        return ""

    parts = ['<div class="profile-container">']
    if profile_data['header']:
        parts.append(f'<img src="{escape_html(profile_data["header"])}" class="profile-header-photo" alt="Header Photo">')
    else:
        # 添加一个占位符背景，如果头图不存在
        parts.append('<div class="profile-header-photo"></div>')

    parts.append('<div class="profile-details">')
    if profile_data['avatar']:
        parts.append(f'<img src="{escape_html(profile_data["avatar"])}" class="profile-avatar" alt="Avatar">')
    
    if profile_data['bio']:
        safe_bio = escape_html(profile_data['bio'])
        formatted_bio = safe_bio.replace('\n', '<br>')
        parts.append(f'<div class="profile-bio">{formatted_bio}</div>')
    parts.append('</div>') # end profile-details

    parts.append('</div>') # end profile-container
    return '\n'.join(parts)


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
        # 排除头像和头图文件
        if filename.lower() in [USER_AVATAR_FILE.lower(), USER_HEADER_FILE.lower()]:
            continue
            
        parts = filename.split('_')
        if len(parts) >= 2 and parts[0].isdigit():
            tweet_id = parts[0]
            media_map[tweet_id].append(filename)
    for tweet_id in media_map:
        media_map[tweet_id].sort()
    print(f"扫描完成，找到了 {len(media_map)} 个推文的媒体文件。")
    return media_map

def clean_content(original_content, translated_content, media_in_json):
    """从原文和译文中移除媒体短链接。"""
    cleaned_original = original_content
    cleaned_translated = translated_content
    for media_item in media_in_json:
        tco_url = media_item.get('url')
        if tco_url:
            cleaned_original = cleaned_original.replace(tco_url, '')
            cleaned_translated = cleaned_translated.replace(tco_url, '')
    return cleaned_original.strip(), cleaned_translated.strip()

def format_tweet_as_html(tweet, media_files_map):
    """将单个推文对象格式化为HTML字符串。"""
    tweet_id = tweet.get('id', 'N/A')
    user_info = tweet.get('user', {})
    display_name = user_info.get('displayname', 'N/A')
    username = user_info.get('username', 'N/A')
    date = format_datetime_to_cst(tweet.get('date', 'N/A'))
    url = tweet.get('url', '#')
    
    if url.startswith('https://twitter.com/'):
        url = url.replace('https://twitter.com/', 'https://x.com/', 1)

    original_content = tweet.get('rawContent', '')
    translated_content = tweet.get('translatedContent', '')
    media_in_json = tweet.get('media', [])

    cleaned_original, cleaned_translated = clean_content(original_content, translated_content, media_in_json)
    
    # 使用自定义的转义函数
    cleaned_original_html = escape_html(cleaned_original).replace('\n', '<br>')
    cleaned_translated_html = escape_html(cleaned_translated).replace('\n', '<br>')

    stats_line = f"💬 {tweet.get('replyCount', 0)} 🔁 {tweet.get('retweetCount', 0)} ❤️ {tweet.get('likeCount', 0)} ❞ {tweet.get('quoteCount', 0)}"
    actual_media_files = media_files_map.get(tweet_id, [])

    html_parts = ['<div class="tweet">']
    html_parts.append(f'<div class="tweet-header"><h2>{escape_html(display_name)}<span>@{escape_html(username)}</span></h2><p class="date">{date}</p></div>')
    
    html_parts.append('<div class="tweet-content">')
    if cleaned_translated or cleaned_original:
        html_parts.append('<blockquote>')
        if cleaned_translated:
            html_parts.append(f'<p>{cleaned_translated_html}</p>')
            if cleaned_original:
                html_parts.append(f'<p class="original-text">原文: {cleaned_original_html}</p>')
        elif cleaned_original:
            html_parts.append(f'<p>{cleaned_original_html}</p>')
        html_parts.append('</blockquote>')
    html_parts.append('</div>')

    if actual_media_files:
        html_parts.append('<div class="media-container">')
        for media_file in actual_media_files:
            file_path = f"{MEDIA_FOLDER}/{media_file}"
            safe_path = escape_html(file_path)
            if media_file.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
                html_parts.append(f'<img src="{safe_path}" alt="媒体图片" loading="lazy">')
            elif media_file.lower().endswith(('.mp4', '.mov', '.webm')):
                html_parts.append(f'<video src="{safe_path}" controls muted loop playsinline></video>')
            else:
                html_parts.append(f'<p><a href="{safe_path}">未知媒体文件: {escape_html(media_file)}</a></p>')
        html_parts.append('</div>')

    html_parts.append(f'<div class="tweet-footer"><span class="stats">{stats_line}</span><a href="{escape_html(url)}" target="_blank" rel="noopener noreferrer"> 查看原文 </a></div>')
    html_parts.append('</div>')
    
    return "\n".join(html_parts)

def process_tweets():
    """主处理函数，负责读取和写入单个HTML文件。"""
    if not os.path.exists(JSONL_FILE):
        print(f"错误：找不到JSONL文件 '{JSONL_FILE}'。请确保文件在当前目录下。")
        return
        
    # 【已修改】从JSONL文件名中提取用户名以创建标题
    jsonl_base_name = os.path.basename(JSONL_FILE)
    # 假设文件名的第一部分是用户名 (例如 'username_all_tweets...')
    username_from_file = jsonl_base_name.split('_')[0]
    title = f"{username_from_file} 的推文存档"
    print(f"ℹ️  将使用标题: '{title}'")

    profile_data = read_user_profile(
        os.path.abspath(JSONL_FILE),
        MEDIA_FOLDER
    )
    
    media_files_map = scan_media_folder(MEDIA_FOLDER)
    mismatched_count = 0
    
    # 【已修改】简化文件处理，直接写入单个输出文件
    try:
        with open(OUTPUT_FILENAME, 'w', encoding='utf-8') as f_out, \
             open(JSONL_FILE, 'r', encoding='utf-8') as f_jsonl, \
             open(MISMATCH_LOG_FILE, 'w', encoding='utf-8') as f_log:

            print(f"\n正在处理推文并生成 HTML 文件: '{OUTPUT_FILENAME}'...")
            f_log.write('--- 媒体文件数量不匹配记录 ---\n\n')

            # 写入文件头
            profile_html_content = format_profile_as_html(profile_data)
            f_out.write(get_html_header(title, profile_html_content))

            for line in f_jsonl:
                try:
                    tweet = json.loads(line)
                except json.JSONDecodeError:
                    continue

                chunk_content = format_tweet_as_html(tweet, media_files_map)
                
                # 【已删除】移除了文件大小检查和分块逻辑
                f_out.write(chunk_content + "\n")
                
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
            
            # 写入文件尾
            f_out.write(get_html_footer())

    except Exception as e:
        print(f"\n处理过程中发生错误: {e}")
        return

    print("\n--- 处理完成！ ---\n")
    print(f"✅ 已生成 HTML 文件: {OUTPUT_FILENAME}")
    
    if mismatched_count > 0:
        print(f"\n⚠️ 发现 {mismatched_count} 条推文的媒体文件数量不匹配，详情请查看 '{MISMATCH_LOG_FILE}'。")
    else:
        print(f"\n✅ 所有推文的媒体文件数量均匹配。")

if __name__ == '__main__':
    process_tweets()
