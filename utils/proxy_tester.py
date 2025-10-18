import socket
import requests

# --- 配置区 ---
PROXY_HOST = '127.0.0.1'
PROXY_PORT = 7897
# 使用一个可靠的、全球可访问的网站进行测试
TEST_URL = 'https://www.google.com'
# 设置一个较短的超时时间，避免长时间等待
TIMEOUT = 5

# --- 函数定义 ---

def check_port_open(host, port):
    """检查指定的TCP端口是否开放"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(2) # 设置一个2秒的超时
    try:
        # connect_ex 返回0表示成功，否则是错误码
        if s.connect_ex((host, port)) == 0:
            print(f"✅ 端口检查: {host}:{port} 是开放的。")
            return True
        else:
            print(f"❌ 端口检查: {host}:{port} 是关闭的或无法访问。")
            return False
    except socket.error as e:
        print(f"❌ 端口检查: 发生错误 {e}")
        return False
    finally:
        s.close()

def test_http_proxy(host, port):
    """尝试使用HTTP代理协议连接"""
    proxy_url = f"http://{host}:{port}"
    proxies = {
        'http': proxy_url,
        'https': proxy_url,
    }
    print("\n--- 正在测试 HTTP 代理协议 ---")
    try:
        response = requests.get(TEST_URL, proxies=proxies, timeout=TIMEOUT)
        if response.status_code == 200:
            print(f"✅ 成功: {host}:{port} 支持作为 HTTP 代理。")
            return True
        else:
            print(f"⚠️ 失败: 作为 HTTP 代理连接成功，但网站返回状态码 {response.status_code}。")
            return False
    except requests.exceptions.ProxyError as e:
        print(f"❌ 失败: 作为 HTTP 代理连接失败。代理拒绝连接或协议不匹配。")
        # print(f"   详细错误: {e}") # 取消注释以查看更详细的错误
    except requests.exceptions.RequestException as e:
        print(f"❌ 失败: 作为 HTTP 代理测试时发生网络错误。")
        # print(f"   详细错误: {e}")
    return False

def test_socks_proxy(host, port):
    """尝试使用SOCKS5代理协议连接"""
    # 使用 socks5h 可以在代理服务器端解析DNS，这通常是期望的行为
    proxy_url = f"socks5h://{host}:{port}"
    proxies = {
        'http': proxy_url,
        'https': proxy_url,
    }
    print("\n--- 正在测试 SOCKS5 代理协议 ---")
    try:
        response = requests.get(TEST_URL, proxies=proxies, timeout=TIMEOUT)
        if response.status_code == 200:
            print(f"✅ 成功: {host}:{port} 支持作为 SOCKS5 代理。")
            return True
        else:
            print(f"⚠️ 失败: 作为 SOCKS5 代理连接成功，但网站返回状态码 {response.status_code}。")
            return False
    except requests.exceptions.ProxyError as e:
        print(f"❌ 失败: 作为 SOCKS5 代理连接失败。代理拒绝连接或协议不匹配。")
        # print(f"   详细错误: {e}")
    except requests.exceptions.RequestException as e:
        print(f"❌ 失败: 作为 SOCKS5 代理测试时发生网络错误。")
        # print(f"   详细错误: {e}")
    return False


# --- 主程序 ---
if __name__ == "__main__":
    print(f"开始检测代理服务器 {PROXY_HOST}:{PROXY_PORT} ...\n")

    if check_port_open(PROXY_HOST, PROXY_PORT):
        # 如果端口开放，则继续测试协议
        http_ok = test_http_proxy(PROXY_HOST, PROXY_PORT)
        socks_ok = test_socks_proxy(PROXY_HOST, PROXY_PORT)

        print("\n--- ✨ 检测总结 ✨ ---")
        if http_ok and not socks_ok:
            print("你的代理是 HTTP 代理。请在命令行中设置:")
            print(f"set HTTP_PROXY=http://{PROXY_HOST}:{PROXY_PORT}")
            print(f"set HTTPS_PROXY=http://{PROXY_HOST}:{PROXY_PORT}")
            print("set ALL_PROXY=") # 建议清空
        elif socks_ok and not http_ok:
            print("你的代理是 SOCKS5 代理。请在命令行中设置:")
            print(f"set ALL_PROXY=socks5://{PROXY_HOST}:{PROXY_PORT}")
            print("set HTTP_PROXY=") # 建议清空
            print("set HTTPS_PROXY=") # 建议清空
        elif http_ok and socks_ok:
             print("你的代理同时支持 HTTP 和 SOCKS5 协议。推荐使用 SOCKS5:")
             print(f"set ALL_PROXY=socks5://{PROXY_HOST}:{PROXY_PORT}")
        else:
            print("端口是开放的，但无法通过 HTTP 或 SOCKS5 代理成功访问外部网站。")
            print("请检查：")
            print("1. 你的代理客户端的规则设置是否正确（是否允许访问 " + TEST_URL + "）。")
            print("2. 你的代理服务器本身是否能正常连接到互联网。")
            print("3. 是否有防火墙阻止了 Python 程序访问网络。")

    else:
        print("\n--- ✨ 检测总结 ✨ ---")
        print(f"无法连接到 {PROXY_HOST}:{PROXY_PORT}。")
        print("请确认：")
        print("1. 你的代理软件（如 Clash, V2RayN 等）已经启动。")
        print(f"2. 代理软件正在监听 {PROXY_PORT} 端口。")

    print("\n检测完成。 (oﾟ▽ﾟ)o")