import json
import requests
import random
import hashlib
import time
import os
from datetime import datetime

# --- 配置区域 ---
APP_ID = '在此填入你的APP ID'
SECRET_KEY = '在此填入你的密钥'

INPUT_JSONL_FILE = 'all_tweets_archive_sorted.jsonl'
OUTPUT_JSONL_FILE = 'all_tweets_archive_translated.jsonl'
TRANSLATED_FIELD_NAME = 'translatedContent'

# 用于断点续传的进度文件名
PROGRESS_FILE = 'translation_progress.txt'
# 【新】用于记录单行翻译失败的日志文件名
TRANSLATION_ERROR_LOG_FILE = 'translation_errors.txt'

FROM_LANG = 'auto' 
TO_LANG = 'zh' 

API_URL = 'http://api.fanyi.baidu.com/api/trans/vip/translate'
DELAY_BETWEEN_REQUESTS = 1.0
# --- 配置结束 ---


def make_translation_request(query):
    """对单个文本调用百度翻译API，并在每次调用后暂停。"""
    if not query or not query.strip():
        return "" 

    salt = str(random.randint(32768, 65536))
    sign_str = f"{APP_ID}{query}{salt}{SECRET_KEY}"
    sign = hashlib.md5(sign_str.encode('utf-8')).hexdigest()
    
    payload = {'q': query, 'from': FROM_LANG, 'to': TO_LANG, 'appid': APP_ID, 'salt': salt, 'sign': sign}
    
    try:
        response = requests.post(API_URL, params=payload, timeout=10)
        response.raise_for_status()
        result = response.json()
        
        time.sleep(DELAY_BETWEEN_REQUESTS)
        
        if 'error_code' in result:
            print(f"    > API错误: {result.get('error_msg', '未知错误')} (代码: {result['error_code']})")
            return None
            
        return result['trans_result'][0]['dst']
    except requests.exceptions.RequestException as e:
        print(f"    > 网络请求错误: {e}")
        time.sleep(DELAY_BETWEEN_REQUESTS)
        return None
    except Exception as e:
        print(f"    > 未知错误: {e}")
        time.sleep(DELAY_BETWEEN_REQUESTS)
        return None

def translate_jsonl_file():
    """主函数，【已更新】支持断点续传、分行翻译和失败行记录。"""
    if APP_ID == '在此填入你的APP ID' or SECRET_KEY == '在此填入你的密钥':
        print("错误：请先在脚本中填写您的百度翻译 APP ID 和 密钥！")
        return

    if not os.path.exists(INPUT_JSONL_FILE):
        print(f"错误：找不到输入文件 '{INPUT_JSONL_FILE}'。")
        return
    
    # --- 断点续传逻辑 ---
    start_from_line = 0
    output_file_mode = 'w'
    log_file_mode = 'w' # 默认是写入模式

    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, 'r') as f:
                start_from_line = int(f.read().strip())
            if os.path.exists(OUTPUT_JSONL_FILE):
                output_file_mode = 'a'
                log_file_mode = 'a' # 日志文件也用追加模式
                print(f"检测到进度文件，将从第 {start_from_line + 1} 行开始继续翻译...")
            else:
                print("警告：找到进度文件但输出文件丢失，将从头开始翻译。")
                start_from_line = 0
        except (ValueError, IOError) as e:
            print(f"警告：读取进度文件失败 ({e})，将从头开始翻译。")
            start_from_line = 0
    
    if start_from_line == 0:
        print(f"开始新的翻译任务...")

    try:
        with open(INPUT_JSONL_FILE, 'r', encoding='utf-8') as f_in, \
             open(OUTPUT_JSONL_FILE, output_file_mode, encoding='utf-8') as f_out, \
             open(TRANSLATION_ERROR_LOG_FILE, log_file_mode, encoding='utf-8') as f_log:
            
            # 如果是全新的任务，给日志文件写一个标题
            if start_from_line == 0:
                f_log.write(f"--- 翻译失败行记录 ---\n开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

            current_line_index = 0
            for line in f_in:
                if current_line_index < start_from_line:
                    current_line_index += 1
                    continue
                
                try:
                    tweet = json.loads(line)
                    original_content = tweet.get('rawContent', '')
                    tweet_id = tweet.get('id', 'N/A')
                    
                    print(f"\n正在处理第 {current_line_index + 1} 条推文 (ID: {tweet_id})...")
                    
                    final_translated_content = ""
                    if original_content and original_content.strip():
                        lines_to_translate = original_content.split('\n')
                        translated_lines = []
                        
                        if len(lines_to_translate) > 1:
                            print(f"  > 检测到 {len(lines_to_translate)} 行文本，开始逐行翻译：")

                        for i, single_line in enumerate(lines_to_translate):
                            print(f"    - 翻译第 {i+1}/{len(lines_to_translate)}行...")
                            translated_line = make_translation_request(single_line)
                            
                            # 【核心修改】处理翻译失败的情况
                            if translated_line is None:
                                # 1. 将空字符串添加到结果列表
                                translated_lines.append("")
                                # 2. 将错误信息写入日志文件
                                error_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                                log_entry = (
                                    f"--------------------\n"
                                    f"时间: {error_time}\n"
                                    f"翻译失败详情:\n"
                                    f"  - 源文件行号: {current_line_index + 1}\n"
                                    f"  - 推文 ID: {tweet_id}\n"
                                    f"  - 推文内行号: {i + 1}\n"
                                    f"  - 失败行原文: {single_line}\n"
                                    f"--------------------\n\n"
                                )
                                f_log.write(log_entry)
                                f_log.flush() # 立即将日志写入磁盘
                            else:
                                translated_lines.append(translated_line)
                        
                        final_translated_content = '\n'.join(translated_lines)

                    tweet[TRANSLATED_FIELD_NAME] = final_translated_content
                    if final_translated_content:
                        print(f"  > 推文翻译完成。")
                    
                    f_out.write(json.dumps(tweet, ensure_ascii=False) + '\n')
                    
                    with open(PROGRESS_FILE, 'w') as f_progress:
                        f_progress.write(str(current_line_index + 1))
                        
                except json.JSONDecodeError:
                    print(f"警告：第 {current_line_index + 1} 行不是有效的JSON，已跳过。")
                
                current_line_index += 1
        
        print("\n--- 翻译任务全部完成！ ---")
        if os.path.exists(PROGRESS_FILE):
            os.remove(PROGRESS_FILE)
            print("已成功删除进度文件。")
        print(f"现在，您可以运行 convert_to_md.py 来生成最终的Markdown文件。")

    except Exception as e:
        print(f"\n脚本因意外错误而终止: {e}")
        print("当前进度已保存在 'translation_progress.txt' 文件中。")
        print("下次运行时，脚本将自动从中断处继续。")

if __name__ == '__main__':
    translate_jsonl_file()