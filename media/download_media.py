import os
import json
import subprocess
import time
import random

# --- 配置区 ---
# 包含推文数据的 JSONL 文件名
JSONL_FILE = "all_tweets_archive.jsonl"
# 你从浏览器导出的 cookie 文件名
COOKIES_FILE = "cookies.txt"
# 所有媒体文件最终保存的文件夹名
DOWNLOAD_DIRECTORY = "downloads_from_jsonl"
# 记录下载失败链接的文件
FAILED_LOG_FILE = "failed_downloads.txt"
# 记录进度的文件，用于断点续传
PROGRESS_FILE = "progress.txt"
# --- 配置结束 ---

def take_a_long_break():
    """执行一次较长时间的随机休息"""
    sleep_minutes = random.uniform(10, 15)
    sleep_seconds = int(sleep_minutes * 60)
    print(f"\n--- 触发长时间休息机制 ---")
    print(f"将暂停 {sleep_minutes:.2f} 分钟 (即 {sleep_seconds} 秒)，以防止API限制...")
    # 清除进度条所在行
    print("\r" + " "*80 + "\r", end="")
    time.sleep(sleep_seconds)
    print("--- 休息结束，继续执行 ---\n")

def take_a_short_break():
    """下载成功后短暂休息1-2秒"""
    sleep_duration = random.uniform(1, 2)
    time.sleep(sleep_duration)

def load_progress():
    """读取进度文件，返回上次处理到的行号"""
    if not os.path.exists(PROGRESS_FILE):
        return 0
    try:
        with open(PROGRESS_FILE, 'r') as f:
            content = f.read().strip()
            if content:
                return int(content)
            return 0
    except (ValueError, IOError):
        print(f"警告：进度文件 '{PROGRESS_FILE}' 内容格式错误或无法读取，将从头开始。")
        return 0

def save_progress(line_num):
    """将当前处理完的行号写入进度文件"""
    with open(PROGRESS_FILE, 'w') as f:
        f.write(str(line_num))

def download_from_jsonl():
    """
    解析JSONL文件下载媒体，支持断点续传、进度条、定时休息、失败重试和自定义命名。
    """
    print("--- Twitter JSONL 媒体批量下载脚本 (v3 - 逻辑修复版) ---")

    # 1. 检查必需的文件
    if not os.path.exists(JSONL_FILE):
        print(f"错误：找不到数据文件 '{JSONL_FILE}'。")
        return

    if not os.path.exists(COOKIES_FILE):
        print(f"警告：找不到Cookie文件 '{COOKIES_FILE}'。下载受限内容可能失败。")

    # 2. 创建下载目录
    if not os.path.exists(DOWNLOAD_DIRECTORY):
        print(f"创建下载目录: {DOWNLOAD_DIRECTORY}")
        os.makedirs(DOWNLOAD_DIRECTORY)

    # 3. 加载进度并计算总行数
    start_line = load_progress()
    print("正在计算总行数...")
    with open(JSONL_FILE, 'r', encoding='utf-8') as f:
        total_lines = sum(1 for _ in f)

    if total_lines == 0:
        print("数据文件为空，脚本结束。")
        return

    if start_line > 0:
        print(f"检测到进度记录，将从第 {start_line + 1} 行开始继续。")

    # 4. 读取 JSONL 文件并处理
    media_tweets_found_session = 0
    download_attempts_session = 0
    processed_since_break = 0

    with open(JSONL_FILE, 'r', encoding='utf-8') as f:
        for current_line_num, line in enumerate(f, 1):

            if current_line_num <= start_line:
                continue

            percent = (current_line_num / total_lines) * 100
            progress_text = f"进度: {current_line_num}/{total_lines} ({percent:.2f}%)"
            print(progress_text, end='\r')

            line = line.strip()
            if not line:
                save_progress(current_line_num)
                continue

            try:
                tweet_data = json.loads(line)
            except json.JSONDecodeError:
                save_progress(current_line_num)
                continue

            if "https://t.co/" in tweet_data.get("rawContent", ""):
                target_url = tweet_data.get("originalTweetUrl") or tweet_data.get("url")

                if not target_url:
                    save_progress(current_line_num)
                    continue

                print("\r" + " " * 80 + "\r", end="")
                print(f"[{current_line_num}/{total_lines}] 发现媒体，准备下载: {target_url}")

                media_tweets_found_session += 1
                download_attempts_session += 1
                processed_since_break += 1

                for attempt in range(2):
                    command = [
                        "gallery-dl", "-D", DOWNLOAD_DIRECTORY,
                        "--filename", "{tweet_id}_{num}.{extension}", target_url
                    ]
                    if os.path.exists(COOKIES_FILE):
                        command.insert(1, "--cookies")
                        command.insert(2, COOKIES_FILE)

                    try:
                        subprocess.run(command, check=True, capture_output=True, text=True, encoding='utf-8')
                        print("  -> 状态: 成功。")
                        take_a_short_break()
                        break
                    except FileNotFoundError:
                        print("致命错误：找不到 'gallery-dl' 命令。")
                        return
                    except subprocess.CalledProcessError:
                        if attempt == 0:
                            print("  -> 状态: 首次下载失败！")
                            with open(FAILED_LOG_FILE, 'a', encoding='utf-8') as log:
                                log.write(f"{target_url}\n")
                            print(f"  -> 失败链接已记录。将休息后重试。")
                            take_a_long_break()
                            processed_since_break = 0 # 失败重试的大休息后也重置计数器
                            print(f"  -> 准备重试 (第 2/2 次)...")
                        else:
                            print(f"  -> 状态: 重试失败！已跳过此链接。")

            save_progress(current_line_num)

            # 检查是否需要定时休息
            if processed_since_break > 0 and processed_since_break % 10 == 0:
                take_a_long_break()
                processed_since_break = 0 # <-- 【核心修复】在这里重置计数器

    # 脚本结束
    print("\n" + "="*30)
    print("      脚本执行完毕")
    print("="*30)
    print(f"总共处理了 {total_lines} 行。")
    print(f"本次运行中，发现 {media_tweets_found_session} 条新媒体推文，尝试了 {download_attempts_session} 次下载任务。")
    print(f"所有文件均已保存到 '{DOWNLOAD_DIRECTORY}' 文件夹中。")
    if os.path.exists(FAILED_LOG_FILE):
        print(f"部分下载失败，详情请查看日志文件: '{FAILED_LOG_FILE}'。")
    
    if os.path.exists(PROGRESS_FILE) and load_progress() >= total_lines:
        os.remove(PROGRESS_FILE)
        print(f"任务全部完成，已自动删除进度文件 '{PROGRESS_FILE}'。")


if __name__ == "__main__":
    download_from_jsonl()

