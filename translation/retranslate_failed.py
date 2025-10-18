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

# 输入文件：第一次翻译后的文件和第一次的错误日志
INPUT_JSONL_FILE = 'all_tweets_archive_translated.jsonl'
PRIMARY_ERROR_LOG_FILE = 'translation_errors.txt'

# 输出文件：修正后的最终文件和第二次尝试的错误日志
FINAL_OUTPUT_JSONL_FILE = 'all_tweets_archive_retranslated.jsonl'
RETRANSLATION_ERROR_LOG_FILE = 'retranslation_errors.txt'

# 其他配置（与之前脚本保持一致）
TRANSLATED_FIELD_NAME = 'translatedContent'
FROM_LANG = 'auto' 
TO_LANG = 'zh' 
API_URL = 'https://api.fanyi.baidu.com/api/trans/vip/translate'
DELAY_BETWEEN_REQUESTS = 1.0
# --- 配置结束 ---

def parse_error_log(log_file_path):
    """解析错误日志文件，提取所有唯一的失败推文ID。"""
    failed_ids = set()
    if not os.path.exists(log_file_path):
        print(f"警告：找不到错误日志文件 '{log_file_path}'。")
        return failed_ids
    
    with open(log_file_path, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip().startswith('- 推文 ID:'):
                try:
                    tweet_id = line.split(':')[1].strip()
                    if tweet_id:
                        failed_ids.add(tweet_id)
                except IndexError:
                    continue # 忽略格式不正确的行
    return failed_ids

def make_translation_request(query):
    """对单个文本调用百度翻译API。（此函数与之前版本相同）"""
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
    except Exception as e:
        print(f"    > 网络或未知错误: {e}")
        time.sleep(DELAY_BETWEEN_REQUESTS)
        return None

def retranslate_failed_entries():
    """主函数，负责读取、定位、重试和写入。"""
    if APP_ID == '在此填入你的APP ID' or SECRET_KEY == '在此填入你的密钥':
        print("错误：请先在脚本中填写您的百度翻译 APP ID 和 密钥！")
        return

    # 检查所有必需的输入文件是否存在
    if not os.path.exists(INPUT_JSONL_FILE) or not os.path.exists(PRIMARY_ERROR_LOG_FILE):
        print(f"错误：必需的输入文件 '{INPUT_JSONL_FILE}' 或 '{PRIMARY_ERROR_LOG_FILE}' 不存在。")
        return

    # 1. 解析错误日志获取失败ID
    failed_tweet_ids = parse_error_log(PRIMARY_ERROR_LOG_FILE)
    if not failed_tweet_ids:
        print("错误日志中没有找到任何失败的推文ID。无需重新翻译。")
        return
    
    print(f"从错误日志中解析出 {len(failed_tweet_ids)} 个需要重新翻译的推文ID。")

    attempted_count = 0
    failed_again_count = 0

    with open(INPUT_JSONL_FILE, 'r', encoding='utf-8') as f_in, \
         open(FINAL_OUTPUT_JSONL_FILE, 'w', encoding='utf-8') as f_out, \
         open(RETRANSLATION_ERROR_LOG_FILE, 'w', encoding='utf-8') as f_log:
        
        f_log.write(f"--- 第二次翻译尝试失败记录 ---\n开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        for line_num, line in enumerate(f_in, 1):
            try:
                tweet = json.loads(line)
                tweet_id = tweet.get('id')
                
                # 2. 检查当前推文ID是否在失败列表中
                if tweet_id in failed_tweet_ids:
                    attempted_count += 1
                    print(f"\n[第 {line_num} 行] 正在重新翻译失败的推文 (ID: {tweet_id})...")
                    
                    original_content = tweet.get('rawContent', '')
                    final_translated_content = ""
                    
                    if original_content and original_content.strip():
                        lines_to_translate = original_content.split('\n')
                        translated_lines = []
                        translation_successful = True # 标记本次重试是否成功

                        for i, single_line in enumerate(lines_to_translate):
                            print(f"    - 翻译第 {i+1}/{len(lines_to_translate)}行...")
                            translated_line = make_translation_request(single_line)
                            
                            if translated_line is None:
                                translation_successful = False
                                translated_lines.append("") # 失败时添加空行
                                
                                # 记录到新的错误日志
                                error_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                                log_entry = (
                                    f"--------------------\n"
                                    f"时间: {error_time}\n"
                                    f"再次翻译失败:\n"
                                    f"  - 源文件行号: {line_num}\n"
                                    f"  - 推文 ID: {tweet_id}\n"
                                    f"  - 推文内行号: {i + 1}\n"
                                    f"  - 失败行原文: {single_line}\n"
                                    f"--------------------\n\n"
                                )
                                f_log.write(log_entry)
                                f_log.flush()
                            else:
                                translated_lines.append(translated_line)
                        
                        final_translated_content = '\n'.join(translated_lines)
                    
                    # 更新推文对象中的翻译内容
                    tweet[TRANSLATED_FIELD_NAME] = final_translated_content

                    if not translation_successful:
                        failed_again_count += 1
                        print(f"  > 推文 {tweet_id} 再次翻译失败，详情已记录到 '{RETRANSLATION_ERROR_LOG_FILE}'。")
                    else:
                        print(f"  > 推文 {tweet_id} 重新翻译成功！")

                # 3. 将（可能已更新的）推文对象写入新文件
                f_out.write(json.dumps(tweet, ensure_ascii=False) + '\n')

            except json.JSONDecodeError:
                print(f"警告：源文件第 {line_num} 行不是有效的JSON，已原样跳过。")
                continue

    print("\n--- 重新翻译完成！ ---")
    print(f"总共尝试重新翻译: {attempted_count} 条推文。")
    print(f"成功: {attempted_count - failed_again_count} 条。")
    print(f"再次失败: {failed_again_count} 条。")
    print(f"最终的、修正过的完整存档已保存到 '{FINAL_OUTPUT_JSONL_FILE}'。")
    if failed_again_count > 0:
        print(f"再次失败的详情请查看日志 '{RETRANSLATION_ERROR_LOG_FILE}'。")
    print("\n现在，请确保您的 `convert_to_md.py` 脚本读取的是这个最终生成的文件。")


if __name__ == '__main__':
    retranslate_failed_entries()