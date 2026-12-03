"""飞书自定义机器人 interactive 卡片模板。"""

from html import escape
import re
from urllib.parse import urlsplit

from notification.results import ResultSummary


def owner_ids(values: list[str] | tuple[str, ...]) -> list[str]:
    """只接受明确的 Open ID/User ID，不将姓名或 email 当作飞书 ID。"""
    return list(dict.fromkeys(
        value for value in values
        if isinstance(value, str) and value != "all"
        and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value)
    ))[:20]


def build_card(
    summary: ResultSummary, project: str, env: str,
    fallback_owners: list[str], report_url: str = "", pipeline_error: str = "",
) -> dict:
    bad = summary.has_failure or bool(pipeline_error)
    text = (
        f"环境：{escape(env)}\n"
        f"总数：{summary.total}　成功：{summary.count('passed')}　"
        f"失败：{summary.count('failed')}　异常：{summary.count('broken')}　"
        f"跳过：{summary.count('skipped')}　未知：{summary.count('unknown')}\n"
        f"通过率：{summary.pass_rate:.1f}%（成功/全部）\n"
        f"耗时：{summary.duration_seconds:.2f}s　pytest 退出码：{summary.exit_code}"
    )
    elements = [{"tag": "div", "text": {"tag": "lark_md", "content": text}}]
    if pipeline_error:
        elements.append({"tag": "div", "text": {
            "tag": "lark_md", "content": "编排异常：" + escape(pipeline_error),
        }})
    if summary.failures:
        lines = [f"- {escape(t.name[:180])}（{t.status}）" for t in summary.failures[:5]]
        if len(summary.failures) > 5:
            lines.append(f"另有 {len(summary.failures) - 5} 个失败，请查看报告。")
        elements.append({"tag": "div", "text": {
            "tag": "lark_md", "content": "**失败用例**\n" + "\n".join(lines),
        }})
    if bad:
        owners = []
        for test in summary.failures:
            owners.extend(owner_ids(test.owners) or owner_ids(fallback_owners))
        if not summary.failures:
            owners.extend(owner_ids(fallback_owners))
        mentions = " ".join(f'<at id="{owner}"></at>' for owner in owner_ids(owners))
        if mentions:
            elements.append({"tag": "div", "text": {"tag": "lark_md", "content": mentions}})
    url = urlsplit(report_url)
    if (
        url.scheme in ("https", "http") and url.netloc
        and url.username is None and url.password is None
    ):
        elements.append({"tag": "action", "actions": [{
            "tag": "button", "text": {"tag": "plain_text", "content": "查看报告"},
            "url": report_url, "type": "primary",
        }]})
    return {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "template": "red" if bad else ("green" if summary.total else "grey"),
                "title": {"tag": "plain_text", "content": (
                    f"{project[:80]}：{'执行失败' if bad else ('执行通过' if summary.total else '无测试结果')}"
                )},
            },
            "elements": elements,
        },
    }
