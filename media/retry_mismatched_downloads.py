import os
import subprocess
import time
import random

# --- 配置区 ---
# 包含媒体不匹配记录的日志文件
MISMATCH_LOG_FILE = "media_mismatch_log.txt"
# 如果再次失败，链接将记录到这个新文件
RETRY_FAILED_LOG_FILE = "mismatch_failed_again.txt"
# 你从浏览器导出的 cookie 文件名
COOKIES_FILE = "cookies.txt"
# 所有媒体文件最终保存的文件夹名
DOWNLOAD_DIRECTORY = "downloads_from_jsonl"
# 用于断点续传的进度文件
PROGRESS_FILE = "mismatch_retry_progress.txt"
# --- 配置结束 ---

def take_a_long_break():
    """执行一次较长时间的随机休息"""
    sleep_minutes = random.uniform(8, 12)
    sleep_seconds = int(sleep_minutes * 60)
    print(f"\n--- 触发长时间休息机制 ---")
    print(f"将暂停 {sleep_minutes:.2f} 分钟 (即 {sleep_seconds} 秒)，以防止API限制...")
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
            return int(content) if content else 0
    except (ValueError, IOError):
        print(f"警告：进度文件 '{PROGRESS_FILE}' 内容格式错误或无法读取，将从头开始。")
        return 0

def save_progress(line_num):
    """将当前处理完的行号写入进度文件"""
    with open(PROGRESS_FILE, 'w') as f:
        f.write(str(line_num))

def retry_mismatched_downloads():
    """
    读取媒体不匹配日志文件并重新尝试下载，捕获并记录失败原因。
    """
    print("--- Twitter 媒体不匹配重试脚本 (带错误诊断) ---")

    # 1. 检查必需的文件并解析URL
    if not os.path.exists(MISMATCH_LOG_FILE):
        print(f"错误：找不到媒体不匹配日志文件 '{MISMATCH_LOG_FILE}'。")
        return

    print("正在从日志文件中提取链接...")
    urls_to_retry = []
    try:
        with open(MISMATCH_LOG_FILE, 'r', encoding='utf-8') as f:
            for line in f:
                clean_line = line.strip()
                if clean_line.startswith("链接:"):
                    # 分割 "链接: " 和 URL
                    url = clean_line.split(' ', 1)[1]
                    urls_to_retry.append(url)
    except Exception as e:
        print(f"读取或解析 '{MISMATCH_LOG_FILE}' 时出错: {e}")
        return

    total_lines = len(urls_to_retry)
    if total_lines == 0:
        print("在日志文件中没有找到任何有效链接，脚本结束。")
        return
    print(f"成功提取 {total_lines} 个链接准备重试。")

    if not os.path.exists(DOWNLOAD_DIRECTORY):
        print(f"警告：下载目录 '{DOWNLOAD_DIRECTORY}' 不存在，将自动创建。")
        os.makedirs(DOWNLOAD_DIRECTORY)

    # 2. 加载进度
    start_line = load_progress()
    if start_line > 0:
        print(f"检测到进度记录，将从第 {start_line + 1} 个链接开始继续。")

    # 3. 循环处理提取出的链接
    download_attempts_session = 0
    processed_since_break = 0

    for current_line_num, target_url in enumerate(urls_to_retry, 1):
        if current_line_num <= start_line:
            continue

        percent = (current_line_num / total_lines) * 100
        progress_text = f"重试进度: {current_line_num}/{total_lines} ({percent:.2f}%)"
        print(progress_text, end='\r')

        print("\r" + " " * 80 + "\r", end="")
        print(f"[{current_line_num}/{total_lines}] 正在重试: {target_url}")
        
        download_attempts_session += 1
        processed_since_break += 1
        success = False
        last_error_message = "未知错误"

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
                print("  -> 状态: 成功！")
                success = True
                take_a_short_break()
                break
            except FileNotFoundError:
                print("致命错误：找不到 'gallery-dl' 命令。请确保它已安装并位于系统路径中。")
                return
            except subprocess.CalledProcessError as e:
                error_output = e.stderr.strip().split('\n')
                last_error_message = error_output[-1] if error_output else "无法捕获 gallery-dl 的具体错误信息。"
                
                if attempt == 0:
                    print(f"  -> 状态: 首次尝试失败。原因: {last_error_message}")
                    print(f"  -> 休息5秒后将重试...")
                    time.sleep(5)

        if not success:
            print(f"  -> 状态: 最终失败！原因: {last_error_message}")
            print(f"  -> 链接及原因已记录到 '{RETRY_FAILED_LOG_FILE}'。")
            with open(RETRY_FAILED_LOG_FILE, 'a', encoding='utf-8') as log:
                log.write(f"{target_url} | ERROR: {last_error_message}\n")

        save_progress(current_line_num)

        if processed_since_break > 0 and processed_since_break % 15 == 0:
            take_a_long_break()
            processed_since_break = 0

    # 脚本结束
    print("\n" + "="*30)
    print("      不匹配媒体重试任务执行完毕")
    print("="*30)
    print(f"总共处理了 {total_lines} 个链接。")
    print(f"本次运行中，尝试了 {download_attempts_session} 次下载任务。")
    if os.path.exists(RETRY_FAILED_LOG_FILE):
        print(f"部分链接依然下载失败，详情请查看日志文件: '{RETRY_FAILED_LOG_FILE}'。")
    
    if os.path.exists(PROGRESS_FILE) and load_progress() >= total_lines:
        os.remove(PROGRESS_FILE)
        print(f"任务全部完成，已自动删除重试进度文件 '{PROGRESS_FILE}'。")

if __name__ == "__main__":
    retry_mismatched_downloads()
