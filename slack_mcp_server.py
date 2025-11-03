import os
from dotenv import load_dotenv
from fastmcp import FastMCP
from slack_sdk import WebClient

load_dotenv()
mcp = FastMCP("Slack MCP Server")

SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN")

# ✅ 코어 함수 정의 (데코레이터 없이)
def _slack_post_message_impl(channel: str, text: str) -> dict:
    """Slack 채널로 메시지를 전송 (구현부)"""
    if not SLACK_BOT_TOKEN:
        return {"dry_run": True, "channel": channel, "text": text[:2000]}
    try:
        client = WebClient(token=SLACK_BOT_TOKEN)
        resp = client.chat_postMessage(channel=channel, text=text)
        if resp.get("ok"):
            return {"ok": True, "ts": resp["ts"], "channel": channel}
        return {"ok": False, "response": resp.data}
    except Exception as e:
        return {"error": f"Slack 전송 중 문제: {e}"}

# ✅ FastMCP 도구로 등록
@mcp.tool
def slack_post_message(channel: str, text: str) -> dict:
    """
    Slack 채널로 메시지를 전송합니다. 채널 예: '#general' 또는 'C123...'
    토큰이 없으면 드라이런으로 동작합니다.
    """
    return _slack_post_message_impl(channel, text)

if __name__ == "__main__":
    mcp.run()
