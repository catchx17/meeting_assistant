import asyncio
import aiohttp
import json
import ssl
import uuid

# Dify API Configuration
DIFY_API_KEY = "app-CFcjT1jG9v0Nqa7Ru6W8tq4F"
DIFY_API_URL = "https://api.dify.ai/v1"

async def test_dify_api():
    print("开始测试 Dify API 连接...")
    
    # 准备测试数据
    headers = {
        "Authorization": f"Bearer {DIFY_API_KEY}",
        "Content-Type": "application/json"
    }
    content = """
作为该组织的管理者，您可以查看和管理该组织中的所有 API Key，组织下最多可以保留 5 个 API Key。

密钥只会在新建后显示一次，请妥善保存。不要与他人共享 API Key，或将其暴露在客户端代码中。

为了保护您的账户安全，一旦 API 密钥被发现泄露，Moonshot AI 可能会将其禁用。"""
    data = {
        "inputs": {
            "content": content
        },
        "response_mode": "blocking",
        "user": str(uuid.uuid4())
    }
    
    # 创建SSL上下文
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE
    
    # 配置连接器
    connector = aiohttp.TCPConnector(ssl=ssl_context)
    
    # 设置超时时间
    timeout = aiohttp.ClientTimeout(total=60)  # 1分钟超时
    
    try:
        print("正在连接到 Dify API...")
        async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
            async with session.post(
                f"{DIFY_API_URL}/workflows/run",
                headers=headers,
                json=data,
                raise_for_status=True
            ) as response:
                print(f"API响应状态码: {response.status}")
                response_text = await response.text()
                print("\n完整的API响应:")
                print(json.dumps(json.loads(response_text), indent=2, ensure_ascii=False))
                
                if response.status == 200:
                    result = json.loads(response_text)
                    if "data" in result:
                        print("\nAPI调用成功!")
                        print("工作流状态:", result["data"].get("status"))
                        print("\n输出内容:")
                        outputs = result["data"].get("outputs", {})
                        print(json.dumps(outputs, indent=2, ensure_ascii=False))
                    else:
                        print("\n警告: 响应中没有 'data' 字段")
                        print("响应内容:", result)
                
    except aiohttp.ClientError as e:
        print(f"\n连接错误: {str(e)}")
    except json.JSONDecodeError as e:
        print(f"\nJSON解析错误: {str(e)}")
    except Exception as e:
        print(f"\n其他错误: {str(e)}")

if __name__ == "__main__":
    print("Dify API 测试工具")
    print("-" * 50)
    print(f"API URL: {DIFY_API_URL}")
    print(f"API Key: {DIFY_API_KEY[:8]}..." if DIFY_API_KEY else "未设置")
    print("-" * 50)
    
    # 运行测试
    asyncio.run(test_dify_api()) 