"""真实登录页预检：解锁已有密码门、核对表单，不提交业务账号。"""

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.account_manager import AccountManager  # noqa: E402
from core.browser_manager import BrowserManager  # noqa: E402
from core.config_manager import ConfigManager, SUPPORTED_ENVS  # noqa: E402
from pages.login_page import LoginPage  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env", choices=SUPPORTED_ENVS, default="dev")
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args()
    settings = ConfigManager.load(args.env)
    folder = PROJECT_ROOT / "reports" / (
        "site-inspection-" + datetime.now().strftime("%Y%m%d_%H%M%S") + "-" + uuid4().hex[:8]
    )
    folder.mkdir(parents=True)
    report = {"env": settings.env, "business_login_attempted": False,
              "login_form_verified": False, "problems": []}
    manager = None
    try:
        manager = BrowserManager.start(settings, headless=not args.headed)
        page = manager.new_page(folder.name)
        login = LoginPage(page)
        login.open()
        url = urlsplit(page.url)
        report["url"] = f"{url.scheme}://{url.netloc}{url.path}"
        report["title"] = page.title()
        checks = {}
        for name in ("USERNAME_INPUT", "PASSWORD_INPUT", "LOGIN_BUTTON"):
            selector = getattr(login._loc, name)
            locator = login._locator(selector)
            checks[name] = {"selector": selector, "count": locator.count(),
                            "visible": locator.is_visible()}
        report["selectors"] = checks
        report["login_form_verified"] = all(c["count"] == 1 and c["visible"] for c in checks.values())
        page.screenshot(path=str(folder / "login-page.png"), full_page=True)
        accounts = AccountManager.load(settings.env)
        states = {}
        for role in ("admin", "tester"):
            account = accounts.get_account(role, env=settings.env)
            states[role] = {
                "username_configured": bool(account.username),
                "username_is_email": bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", account.username)),
                "password_configured": bool(account.password) and "${" not in account.password,
            }
        report["account_states"] = states
        manager.discard_trace(page.context)
    except Exception as exc:
        report["problems"].append(type(exc).__name__)
    finally:
        if manager is not None:
            manager.close()
    destination = PROJECT_ROOT / "reports/real-site-preflight.json"
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "inspection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({**report, "artifacts": str(folder)}, ensure_ascii=False, indent=2))
    return 0 if report["login_form_verified"] and not report["problems"] else 1


if __name__ == "__main__":
    sys.exit(main())
