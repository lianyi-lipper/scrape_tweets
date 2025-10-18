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

# 输入文件：第二次翻译后的文件和第二次的错误日志
INPUT_JSONL_FILE = 'all_tweets_archive_retranslated.jsonl'
RETRY_ERROR_LOG_FILE = 'retranslation_errors.txt'

# 输出文件：这是最终的、100%修正过的文件
FINAL_CORRECTED_JSONL_FILE = 'all_tweets_archive_final_corrected.jsonl'

# 其他配置
TRANSLATED_FIELD_NAME = 'translatedContent'
FROM_LANG = 'auto' 
TO_LANG = 'zh' 
API_URL = 'https://api.fanyi.baidu.com/api/trans/vip/translate'
# 每次API请求之间的延迟
DELAY_BETWEEN_REQUESTS = 1.5
# 每轮完整重试之间的长延迟
DELAY_BETWEEN_CYCLES = 30 
# --- 配置结束 ---

def parse_error_log(log_file_path):
    """解析错误日志文件，提取所有唯一的失败推文ID。"""
    failed_ids = set()
    if not os.path.exists(log_file_path):
        return failed_ids
    with open(log_file_path, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip().startswith('- 推文 ID:'):
                try:
                    failed_ids.add(line.split(':')[1].strip())
                except IndexError:
                    continue
    return failed_ids

def make_translation_request(query):
    """对单个文本调用百度翻译API。"""
    if not query or not query.strip(): return ""
    salt = str(random.randint(32768, 65536))
    sign_str = f"{APP_ID}{query}{salt}{SECRET_KEY}"
    sign = hashlib.md5(sign_str.encode('utf-8')).hexdigest()
    payload = {'q': query, 'from': FROM_LANG, 'to': TO_LANG, 'appid': APP_ID, 'salt': salt, 'sign': sign}
    try:
        response = requests.post(API_URL, params=payload, timeout=15)
        response.raise_for_status()
        result = response.json()
        time.sleep(DELAY_BETWEEN_REQUESTS)
        if 'error_code' in result:
            return None
        return result['trans_result'][0]['dst']
    except Exception:
        time.sleep(DELAY_BETWEEN_REQUESTS)
        return None

def retry_persistently():
    """主函数，持续重试直到所有失败项都成功翻译。"""
    if APP_ID == '在此填入你的APP ID' or SECRET_KEY == '在此填入你的密钥':
        print("错误：请先在脚本中填写您的百度翻译 APP ID 和 密钥！")
        return

    if not os.path.exists(INPUT_JSONL_FILE) or not os.path.exists(RETRY_ERROR_LOG_FILE):
        print(f"错误：必需的输入文件 '{INPUT_JSONL_FILE}' 或 '{RETRY_ERROR_LOG_FILE}' 不存在。")
        return

    # 1. 获取待办列表
    stubborn_ids = parse_error_log(RETRY_ERROR_LOG_FILE)
    if not stubborn_ids:
        print("错误日志中没有找到任何失败的推文ID。任务完成。")
        return
    
    print(f"开始最终重试任务... 目标: {len(stubborn_ids)} 条顽固推文。")
    print("脚本将持续运行，直到所有目标都翻译成功。您可以随时使用 Ctrl+C 停止，但进度不会保存。")

    # 2. 加载全部数据到内存
    print(f"正在加载 '{INPUT_JSONL_FILE}' 到内存...")
    all_tweets = []
    with open(INPUT_JSONL_FILE, 'r', encoding='utf-8') as f:
        for line in f:
            all_tweets.append(json.loads(line))
    print("加载完成。")

    # 3. 开始无限循环，直到待办列表清空
    cycle_count = 0
    while stubborn_ids:
        cycle_count += 1
        print(f"\n--- 第 {cycle_count} 轮重试开始 ---")
        print(f"待办列表剩余: {len(stubborn_ids)} 条")
        
        # 使用list()创建副本，因为我们将在循环中修改原始set
        ids_to_retry_this_cycle = list(stubborn_ids)

        for tweet_id in ids_to_retry_this_cycle:
            # 在内存中找到对应的推文
            tweet_to_update = next((t for t in all_tweets if t.get('id') == tweet_id), None)
            
            if not tweet_to_update:
                print(f"警告：在数据文件中找不到ID {tweet_id}，将从待办列表中移除。")
                stubborn_ids.remove(tweet_id)
                continue

            print(f"  > 正在尝试翻译 ID: {tweet_id} ...")
            original_content = tweet_to_update.get('rawContent', '')
            
            lines_to_translate = original_content.split('\n')
            translated_lines = []
            translation_successful = True

            for single_line in lines_to_translate:
                translated_line = make_translation_request(single_line)
                if translated_line is None:
                    translation_successful = False
                    print(f"    - 失败: 网络或API错误。将在下一轮重试。")
                    break # 一行失败，整个推文就失败，跳出内层循环
                translated_lines.append(translated_line)
            
            if translation_successful:
                final_translated_content = '\n'.join(translated_lines)
                tweet_to_update[TRANSLATED_FIELD_NAME] = final_translated_content
                stubborn_ids.remove(tweet_id) # 从待办列表中移除
                print(f"  \033[92m✔ 成功: ID {tweet_id} 已成功翻译并更新！\033[0m")

        if stubborn_ids:
            print(f"\n--- 第 {cycle_count} 轮结束，仍有 {len(stubborn_ids)} 条剩余 ---")
            print(f"等待 {DELAY_BETWEEN_CYCLES} 秒后开始下一轮...")
            time.sleep(DELAY_BETWEEN_CYCLES)

    # 4. 所有任务完成，将内存数据写入最终文件
    print("\n\033[1m\033[92m--- 所有顽固推文均已成功翻译！ ---\033[0m")
    print(f"正在将最终结果写入 '{FINAL_CORRECTED_JSONL_FILE}'...")

    with open(FINAL_CORRECTED_JSONL_FILE, 'w', encoding='utf-8') as f_out:
        for tweet in all_tweets:
            f_out.write(json.dumps(tweet, ensure_ascii=False) + '\n')
            
    print("任务圆满完成！")
    print("现在，请最后一次更新您的 `convert_to_md.py` 脚本，使其指向这个最终生成的文件。")


if __name__ == '__main__':
    retry_persistently()