import json
import datetime
import asyncio
import traceback
import random
import os
from tqdm.asyncio import tqdm
from twikit import Client
import twikit

# --- 配置区 ---
TARGET_USERNAME = '请修改为您想抓取的目标用户名' # <<< 请修改为您想抓取的目标用户名
OUTPUT_FILENAME = f'{TARGET_USERNAME}_all_tweets_archive.jsonl'
PROGRESS_FILENAME = f'{TARGET_USERNAME}_progress.json'
NO_TWEETS_LOG_FILENAME = f'{TARGET_USERNAME}_no_tweets_log.txt' # <<< 新增：记录无推文时间段的文件名

# ！！！重要：请确保 cookies.txt 文件与此脚本位于同一目录中！！！
COOKIES_FILE = 'cookies.txt'

# --- 抓取逻辑配置 ---
START_DATE = '2015-03-01'  # 抓取的起始日期 (YYYY-MM-DD)
TIME_INTERVAL_DAYS = 7     # 每次搜索查询的时间窗口（天）
PAUSE_AFTER_FETCHES = 4    # 每完成 N 次时间窗口的抓取后暂停
LONG_PAUSE_SECONDS = 600       # 暂停时长（秒）

# -----------------

def load_cookies_from_file(filename="cookies.txt"):
    """从 Netscape 格式的 cookies.txt 文件中加载 auth_token 和 ct0。"""
    cookies = {}
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'): continue
                parts = line.split('\t')
                if len(parts) < 7: parts = line.split()
                if len(parts) >= 7:
                    name, value = parts[-2], parts[-1]
                    if name in ['auth_token', 'ct0']:
                        cookies[name] = value
    except FileNotFoundError:
        return None
    return cookies

def save_progress(last_date_str):
    """保存最后成功处理的日期"""
    with open(PROGRESS_FILENAME, 'w', encoding='utf-8') as f:
        json.dump({'last_date': last_date_str}, f)

def load_progress():
    """加载上次成功处理的日期"""
    if os.path.exists(PROGRESS_FILENAME):
        try:
            with open(PROGRESS_FILENAME, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get('last_date')
        except (json.JSONDecodeError, FileNotFoundError):
            return None
    return None

def count_existing_tweets():
    """统计输出文件中已有的推文数量"""
    if not os.path.exists(OUTPUT_FILENAME):
        return 0
    with open(OUTPUT_FILENAME, 'r', encoding='utf-8') as f:
        return sum(1 for _ in f)

async def main():
    # --- 统一使用 cookies.txt ---
    cookies = load_cookies_from_file(COOKIES_FILE)
    if not cookies or 'auth_token' not in cookies or 'ct0' not in cookies:
        print(f"错误：请确保 '{COOKIES_FILE}' 文件存在，并且包含有效的 'auth_token' 和 'ct0'。 (╯°Д°)╯︵ ┻━┻")
        if not os.path.exists(COOKIES_FILE):
             with open(COOKIES_FILE, 'w', encoding='utf-8') as f:
                 f.write("# Netscape HTTP Cookie File\n")
                 f.write("# 请将从浏览器开发者工具导出的 cookies 内容粘贴到此文件中。\n")
                 f.write("# 确保至少包含 'auth_token' 和 'ct0' 两项。\n")
             print(f"提示: '{COOKIES_FILE}' 不存在，已为您创建模板文件。请填充后重试。")
        return

    # --- 初始化与加载进度 ---
    existing_tweets_count = count_existing_tweets()
    fetched_tweet_ids = set()
    if existing_tweets_count > 0:
        print(f"检测到已有进度，已抓取 {existing_tweets_count} 条推文。正在加载已抓取的推文ID...")
        with open(OUTPUT_FILENAME, 'r', encoding='utf-8') as f:
            for line in tqdm(f, desc="加载ID", unit="条"):
                try:
                    tweet_data = json.loads(line)
                    fetched_tweet_ids.add(tweet_data['id'])
                except (json.JSONDecodeError, KeyError): continue
    
    start_date_obj = datetime.datetime.strptime(START_DATE, '%Y-%m-%d').date()
    last_processed_date_str = load_progress()
    
    if last_processed_date_str:
        print(f"将从保存的日期断点 {last_processed_date_str} 继续抓取。")
        current_date_obj = datetime.datetime.strptime(last_processed_date_str, '%Y-%m-%d').date()
    else:
        print("未检测到有效进度，将从头开始抓取。")
        current_date_obj = start_date_obj

    # --- 登录与获取用户信息 ---
    print("正在初始化客户端并登录...")
    client = Client('en-US', cookies=cookies)
    print(f"登录成功！准备抓取用户 @{TARGET_USERNAME} 的推文...")
    try:
        target_user = await client.get_user_by_screen_name(TARGET_USERNAME)
        total_tweets = target_user.statuses_count
        print(f"成功获取用户ID: {target_user.id}，该用户共有约 {total_tweets} 条推文。")
    except Exception as e:
        print(f"获取用户信息失败: {e}，将使用一个估算值进行显示。")
        total_tweets = existing_tweets_count + 1000

    # --- 基于时间的抓取主循环 ---
    pbar = tqdm(initial=existing_tweets_count, total=total_tweets, desc="抓取进度", unit="条")
    today = datetime.date.today()
    fetch_counter = 0

    while current_date_obj <= today:
        since_date_str = current_date_obj.strftime('%Y-%m-%d')
        until_date_obj = current_date_obj + datetime.timedelta(days=TIME_INTERVAL_DAYS)
        until_date_str = until_date_obj.strftime('%Y-%m-%d')

        query = (
            f'(from:{TARGET_USERNAME}) '
            f'until:{until_date_str} since:{since_date_str} '
            'include:nativeretweets include:replies'
        )
        pbar.write(f"正在搜索时间段: {since_date_str} -> {until_date_str} (包含转推)")
        
        tweets_added_this_interval = 0 # <<< 新增：初始化当前时间段的计数器
        
        try:
            current_batch = await client.search_tweet(query, 'Latest', count=100)
            
            while current_batch:
                newly_fetched_tweets = [t for t in current_batch if t.id not in fetched_tweet_ids]
                
                if newly_fetched_tweets:
                    tweets_to_write = []
                    for tweet in newly_fetched_tweets:
                        fetched_tweet_ids.add(tweet.id)
                        # --- 数据清洗与格式化 ---
                        source_tweet = tweet.retweeted_tweet or tweet
                        raw_content = source_tweet.full_text
                        if source_tweet.urls:
                            for url_entity in source_tweet.urls:
                                raw_content = raw_content.replace(url_entity['url'], url_entity['expanded_url'])
                        if tweet.retweeted_tweet:
                            raw_content = f"RT @{source_tweet.user.screen_name}: {raw_content}"
                        
                        media_list = []
                        media_source = (tweet.retweeted_tweet if getattr(tweet.retweeted_tweet, 'media', None) else tweet)
                        if media_source.media:
                            for item in media_source.media:
                                media_list.append({'type': item.type, 'url': item.url})
                        
                        if isinstance(source_tweet.created_at, str):
                            created_at_iso = source_tweet.created_at
                        else:
                            # 假设它是一个 datetime 对象
                            created_at_iso = source_tweet.created_at.isoformat()
                        original_tweet_url = f'https://twitter.com/{source_tweet.user.screen_name}/status/{source_tweet.id}'
                        
                        tweet_data = {
                            'id': tweet.id,
                            'url': f'https://twitter.com/{tweet.user.screen_name}/status/{tweet.id}',
                            'originalTweetUrl': original_tweet_url,  # <-- 新增的字段
                            'date': created_at_iso, 'rawContent': raw_content,
                            'user': {'username': tweet.user.screen_name, 'id': tweet.user.id, 'displayname': tweet.user.name},
                            'replyCount': tweet.reply_count, 'retweetCount': tweet.retweet_count,
                            'likeCount': tweet.favorite_count, 'quoteCount': tweet.quote_count,
                            'lang': source_tweet.lang, 'media': media_list,
                            'retweetedTweet': getattr(tweet, 'retweeted_status_id', None),
                            'quotedTweet': getattr(tweet, 'quoted_status_id', None),
                            'inReplyToTweetId': getattr(tweet, 'in_reply_to_status_id', None),
                            'inReplyToUser': getattr(tweet, 'in_reply_to_screen_name', None)
                        }
                        tweets_to_write.append(tweet_data)
                    
                    with open(OUTPUT_FILENAME, 'a', encoding='utf-8') as f:
                        for item in tweets_to_write:
                            f.write(json.dumps(item, ensure_ascii=False) + '\n')
                    
                    update_count = len(tweets_to_write)
                    pbar.update(update_count)
                    tweets_added_this_interval += update_count # <<< 新增：更新计数器

                current_batch = await current_batch.next()
                if current_batch: await asyncio.sleep(random.uniform(1, 3))

        except twikit.errors.NotFound:
            pbar.write(f"INFO: 在该时间段内未找到推文，将跳过。")
        
        except Exception as e:
            pbar.write(f"\nERROR: 抓取时出现未知错误！暂停15分钟后重试... ({type(e).__name__})")
            traceback.print_exc()
            await asyncio.sleep(905)
            continue

        # <<< 新增：检查并记录空的时间段 >>>
        if tweets_added_this_interval == 0:
            log_message = f"时间段 {since_date_str} -> {until_date_str} 未获取到新的推文。\n"
            pbar.write(f"LOG: {log_message.strip()}")
            with open(NO_TWEETS_LOG_FILENAME, 'a', encoding='utf-8') as f:
                f.write(log_message)

        save_progress(since_date_str)
        current_date_obj = until_date_obj
        
        fetch_counter += 1
        if fetch_counter % PAUSE_AFTER_FETCHES == 0:
            delay = random.uniform(LONG_PAUSE_SECONDS, LONG_PAUSE_SECONDS + 60)
            pbar.write(f"已完成 {PAUSE_AFTER_FETCHES} 个时间窗口的抓取，将随机暂停 {delay:.2f} 秒...")
            await asyncio.sleep(delay)
        else:
            await asyncio.sleep(random.uniform(5, 10))

    pbar.close()
    print(f"\n成功！所有数据已保存至 {OUTPUT_FILENAME} (oﾟ▽ﾟ)o")
    if os.path.exists(PROGRESS_FILENAME):
        os.remove(PROGRESS_FILENAME)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n检测到手动中断 (Ctrl+C)，程序已退出。当前进度已保存。")