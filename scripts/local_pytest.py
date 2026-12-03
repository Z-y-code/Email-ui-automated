"""供执行编排使用的本地登录模拟入口，全部页面请求均拦截。"""

import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from scripts.verify_phase53 import LOCAL_ACCOUNTS  # noqa: E402


def main() -> int:
    os.environ.update(LOCAL_ACCOUNTS)
    # -p 插件参数会传递到每个 xdist worker，进程内插件实例不会。
    return int(pytest.main(["-p", "scripts.local_site", *sys.argv[1:]]))


if __name__ == "__main__":
    sys.exit(main())
