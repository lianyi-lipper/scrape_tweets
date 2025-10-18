import os
import subprocess
import time
import random

# --- 配置区 ---
# 包含首次失败链接的日志文件
FAILED_LOG_FILE = "failed_downloads.txt"
# 如果再次失败，链接将记录到这个新文件
RETRY_FAILED_LOG_FILE = "failed_again.txt"
# 你从浏览器导出的 cookie 文件名
COOKIES_FILE = "cookies.txt"
# 所有媒体文件最终保存的文件夹名
DOWNLOAD_DIRECTORY = "downloads_from_jsonl"
# 用于断点续传的进度文件
PROGRESS_FILE = "retry_progress.txt"
# --- 配置结束 ---

def take_a_long_break():
    """执行一次较长时间的随机休息"""
    sleep_minutes = random.uniform(8, 12) # 休息时间可以稍微缩短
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

def retry_failed_downloads():
    """
    读取失败日志文件并重新尝试下载，捕获并记录失败原因。
    """
    print("--- Twitter 下载失败重试脚本 (带错误诊断) ---")

    # 1. 检查必需的文件和目录
    if not os.path.exists(FAILED_LOG_FILE):
        print(f"错误：找不到失败日志文件 '{FAILED_LOG_FILE}'。")
        return

    if not os.path.exists(DOWNLOAD_DIRECTORY):
        print(f"警告：下载目录 '{DOWNLOAD_DIRECTORY}' 不存在，将自动创建。")
        os.makedirs(DOWNLOAD_DIRECTORY)

    # 2. 加载进度并计算总行数
    start_line = load_progress()
    print("正在计算总链接数...")
    try:
        with open(FAILED_LOG_FILE, 'r', encoding='utf-8') as f:
            # 过滤掉空行，确保总数准确
            urls = [line for line in f if line.strip()]
            total_lines = len(urls)
    except FileNotFoundError:
        print(f"错误：找不到文件 '{FAILED_LOG_FILE}'")
        return
    
    if total_lines == 0:
        print("失败日志文件为空，无需重试。脚本结束。")
        return
        
    if start_line > 0:
        print(f"检测到进度记录，将从第 {start_line + 1} 个链接开始继续。")

    # 3. 循环处理失败文件中的链接
    download_attempts_session = 0
    processed_since_break = 0

    for current_line_num, target_url in enumerate(urls, 1):
        if current_line_num <= start_line:
            continue

        # 更新并显示进度条
        percent = (current_line_num / total_lines) * 100
        progress_text = f"重试进度: {current_line_num}/{total_lines} ({percent:.2f}%)"
        print(progress_text, end='\r')

        print("\r" + " " * 80 + "\r", end="")
        print(f"[{current_line_num}/{total_lines}] 正在重试: {target_url}")
        
        download_attempts_session += 1
        processed_since_break += 1
        success = False
        last_error_message = "未知错误" # 初始化错误信息

        # 尝试下载，最多重试1次 (总共2次尝试)
        for attempt in range(2):
            command = [
                "gallery-dl", "-D", DOWNLOAD_DIRECTORY,
                "--filename", "{tweet_id}_{num}.{extension}", target_url
            ]
            if os.path.exists(COOKIES_FILE):
                command.insert(1, "--cookies")
                command.insert(2, COOKIES_FILE)
            
            try:
                # 使用 text=True 和 capture_output=True 来捕获输出
                subprocess.run(command, check=True, capture_output=True, text=True, encoding='utf-8')
                print("  -> 状态: 成功！")
                success = True
                take_a_short_break()
                break # 成功则跳出重试循环
            except FileNotFoundError:
                print("致命错误：找不到 'gallery-dl' 命令。请确保它已安装并位于系统路径中。")
                return
            except subprocess.CalledProcessError as e:
                # 捕获 gallery-dl 的 stderr 输出作为错误信息
                error_output = e.stderr.strip().split('\n')
                # 通常最后一行是最关键的错误信息
                last_error_message = error_output[-1] if error_output else "无法捕获 gallery-dl 的具体错误信息。"
                
                if attempt == 0:
                    print(f"  -> 状态: 首次尝试失败。原因: {last_error_message}")
                    print(f"  -> 休息5秒后将重试...")
                    time.sleep(5)
                # 第二次尝试（attempt == 1）失败后，不做任何事，循环结束后会记录失败

        if not success:
            print(f"  -> 状态: 最终失败！原因: {last_error_message}")
            print(f"  -> 链接及原因已记录到 '{RETRY_FAILED_LOG_FILE}'。")
            with open(RETRY_FAILED_LOG_FILE, 'a', encoding='utf-8') as log:
                # 将链接和捕获到的错误信息一起写入日志
                log.write(f"{target_url} | ERROR: {last_error_message}\n")

        save_progress(current_line_num)

        # 检查是否需要定时休息
        if processed_since_break > 0 and processed_since_break % 15 == 0:
            take_a_long_break()
            processed_since_break = 0

    # 脚本结束
    print("\n" + "="*30)
    print("      重试任务执行完毕")
    print("="*30)
    print(f"总共处理了 {total_lines} 个链接。")
    print(f"本次运行中，尝试了 {download_attempts_session} 次下载任务。")
    if os.path.exists(RETRY_FAILED_LOG_FILE):
        print(f"部分链接依然下载失败，详情请查看日志文件: '{RETRY_FAILED_LOG_FILE}'。")
    
    if os.path.exists(PROGRESS_FILE) and load_progress() >= total_lines:
        os.remove(PROGRESS_FILE)
        print(f"任务全部完成，已自动删除重试进度文件 '{PROGRESS_FILE}'。")

if __name__ == "__main__":
    retry_failed_downloads()

