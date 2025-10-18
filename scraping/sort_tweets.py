import json
from datetime import datetime

# --- 配置 ---
input_filename = 'all_tweets_archive.jsonl'
output_filename = 'all_tweets_archive_sorted.jsonl'
# ----------------

def sort_jsonl_by_date(input_file, output_file):
    """
    读取一个 JSONL 文件，根据 'date' 字段从新到旧排序，并写入新文件。
    """
    tweets = []
    
    # 1. 读取并解析文件中的每一行
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            for line in f:
                # 确保行不为空
                if line.strip():
                    tweets.append(json.loads(line))
        print(f"成功读取 {len(tweets)} 条推文。")
    except FileNotFoundError:
        print(f"错误：找不到文件 '{input_file}'。请确保文件名正确且文件存在于同一目录下。")
        return
    except json.JSONDecodeError as e:
        print(f"错误：文件 '{input_file}' 中存在 JSON 格式错误。 {e}")
        return

    # 2. 根据 'date' 字段进行排序
    #    - key=lambda tweet: ... 指定了排序的依据
    #    - datetime.strptime(...) 将日期字符串转换为可比较的 datetime 对象
    #    - reverse=True 表示降序排列（从新到旧）
    print("正在按时间顺序排序...")
    # 推文日期的格式为 'Fri Mar 20 10:51:10 +0000 2015'
    # 对应的 strptime 格式为 '%a %b %d %H:%M:%S %z %Y'
    try:
        tweets.sort(
            key=lambda tweet: datetime.strptime(tweet['date'], '%a %b %d %H:%M:%S %z %Y'),
            reverse=True
        )
    except KeyError:
        print("错误：某些行缺少 'date' 字段，无法进行排序。")
        return
    except ValueError as e:
        print(f"错误：日期格式无法解析。请检查 'date' 字段的格式。 {e}")
        return
        
    # 3. 将排序后的结果写入新文件
    with open(output_file, 'w', encoding='utf-8') as f:
        for tweet in tweets:
            # ensure_ascii=False 保证中日韩等字符能正确写入，而不是被转义
            f.write(json.dumps(tweet, ensure_ascii=False) + '\n')
            
    print(f"排序完成！结果已保存到 '{output_file}'。")

# --- 运行脚本 ---
if __name__ == "__main__":
    sort_jsonl_by_date(input_filename, output_filename)