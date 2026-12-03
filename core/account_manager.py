# -*- coding: utf-8 -*-
"""AccountManager：多账号管理、按环境取号、参数化数据源。

设计要点:
- 单例模式，懒加载（首次取号时自动读取配置）
- 取号优先级: 环境变量覆盖 > 当前环境账号组 > 默认账号组
- 密码脱敏: masked_password + __repr__ 不泄露明文
- @pytest.mark.accounts("admin", "tester") 配合 pytest_generate_tests 自动参数化
"""
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from utils.path_utils import DATA_DIR
from utils.yaml_utils import YamlUtils

from .logger import get_logger

logger = get_logger()

# 环境变量前缀: ACCOUNT_PREFIX_<ROLE>_USERNAME / _PASSWORD / _REAL_NAME
ENV_PREFIX = "ACCOUNT_PREFIX_"


class AccountError(Exception):
    """账号配置异常。"""


@dataclass(frozen=True)
class Account:
    """测试账号对象。"""

    role: str                # 角色名，如 admin / tester
    username: str
    password: str
    real_name: str = ""      # 显示昵称；飞书 @ 使用 owner 标记或配置中的 ID。
    remark: str = ""         # 备注

    @property
    def masked_password(self) -> str:
        """脱敏密码，用于日志安全输出。"""
        if not self.password:
            return ""
        if len(self.password) <= 4:
            return "*" * len(self.password)
        return self.password[:2] + "*" * (len(self.password) - 4) + self.password[-2:]

    def __repr__(self) -> str:
        """安全表示：日志输出不暴露明文密码。"""
        return (
            f"Account(role={self.role!r}, username={self.username!r}, "
            f"password={self.masked_password!r}, real_name={self.real_name!r})"
        )


class AccountManager:
    """账号管理器（单例）。

    用法::

        mgr = AccountManager.load()                  # 自动取 ConfigManager 的 env
        admin = mgr.get_account("admin")             # 当前环境下 admin
        t = mgr.get_account("tester", env="test")    # 指定环境
    """

    _instance: Optional["AccountManager"] = None

    def __new__(cls, *args, **kwargs) -> "AccountManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance


    def __init__(self, env: Optional[str] = None) -> None:
        if getattr(self, "_initialized", False):
            return
        self._initialized = True
        self._env = env
        self._accounts: Dict[str, Any] = {}
        self._loaded = False

    # ---------- 公共 API ----------

    @classmethod
    def load(cls, env: Optional[str] = None) -> "AccountManager":
        """加载账号配置。

        Args:
            env: 运行环境（dev/test/staging/prod），默认取 ConfigManager 的环境。

        Returns:
            AccountManager 实例。
        """
        instance = cls(env)

        # 单例已初始化时 __init__ 不会更新环境，显式加载必须覆盖旧值。
        if env is not None:
            instance._env = env

        # 从 ConfigManager 获取当前环境（若未指定）
        if instance._env is None:
            from .config_manager import ConfigManager

            instance._env = ConfigManager.get_settings().env

        data = YamlUtils.safe_load(DATA_DIR / "accounts.yaml")
        local_path = DATA_DIR / "accounts.local.yaml"
        if local_path.is_file():
            data = YamlUtils.deep_merge(data, YamlUtils.safe_load(local_path))
        data = YamlUtils.resolve_env_placeholders(data)
        instance._accounts = data
        instance._loaded = True
        logger.info(f"账号配置加载完成: env={instance._env}")
        return instance

    def get_account(self, role: str, env: Optional[str] = None) -> Account:
        """获取指定角色的账号。

        查找优先级:
            1. 环境变量覆盖（ACCOUNT_PREFIX_<ROLE>_USERNAME/PASSWORD）
            2. 当前环境账号组（environments.{env}.{role}）
            3. 默认账号组（default.{role}）

        Args:
            role: 角色名（admin/tester/...）。
            env: 环境，默认使用实例环境。

        Returns:
            Account 账号对象。

        Raises:
            AccountError: 账号不存在或配置缺失。
        """
        if not self._loaded:
            self.load(env)

        effective_env = env or self._env

        # 1. 环境变量覆盖（CI Secret 注入）
        if self._try_env_override(role):
            return self._build_from_env(role, effective_env)

        # 2. 当前环境账号组
        env_accounts = self._accounts.get("environments", {}).get(effective_env or "", {})
        account_data = env_accounts.get(role)

        # 3. 默认账号组回退
        if account_data is None:
            account_data = self._accounts.get("default", {}).get(role)

        if account_data is None:
            raise AccountError(
                f"账号角色 '{role}' 在环境 '{effective_env}' 中不存在，"
                f"请检查 data/accounts.yaml"
            )

        return self._to_account(role, account_data)

    def get_accounts(self, roles: List[str], env: Optional[str] = None) -> List[Account]:
        """批量获取多个角色的账号。

        Args:
            roles: 角色名列表。
            env: 环境（可选）。

        Returns:
            Account 列表。
        """
        return [self.get_account(role, env) for role in roles]

    def get_all_roles(self, env: Optional[str] = None) -> List[str]:
        """获取某环境下所有可用角色名。

        Args:
            env: 环境（可选），默认当前环境。

        Returns:
            角色名列表。
        """
        if not self._loaded:
            self.load(env)
        effective_env = env or self._env
        env_accounts = self._accounts.get("environments", {}).get(effective_env or "", {})
        default_accounts = self._accounts.get("default", {})
        roles = set(env_accounts.keys()) | set(default_accounts.keys())
        return sorted(roles)

    # ---------- 私有方法 ----------

    @staticmethod
    def _to_account(role: str, data: Dict[str, Any]) -> Account:
        """将原始字典转为 Account 对象（缺省字段自动补空）。"""
        return Account(
            role=role,
            username=str(data.get("username", "")),
            password=str(data.get("password", "")),
            real_name=str(data.get("real_name", "")),
            remark=str(data.get("remark", "")),
        )

    def _try_env_override(self, role: str) -> bool:
        """检查环境变量是否存在该角色的覆盖账号。"""
        username_key = f"{ENV_PREFIX}{role.upper()}_USERNAME"
        return bool(os.getenv(username_key))

    @staticmethod
    def _build_from_env(role: str, env: Optional[str]) -> Account:
        """从环境变量构建账号。"""
        username = os.getenv(f"{ENV_PREFIX}{role.upper()}_USERNAME", "")
        password = os.getenv(f"{ENV_PREFIX}{role.upper()}_PASSWORD", "")
        real_name = os.getenv(f"{ENV_PREFIX}{role.upper()}_REAL_NAME", role)
        return Account(
            role=role,
            username=username,
            password=password,
            real_name=real_name,
            remark=f"环境变量注入 ({env})",
        )


def pytest_generate_tests(metafunc) -> None:
    """pytest 钩子：支持 @pytest.mark.accounts("admin", "tester") 自动参数化。

    用法::

        @pytest.mark.accounts("admin", "tester")
        def test_login(account: Account):
            ...
    """
    marker = metafunc.definition.get_closest_marker("accounts")
    if marker is None:
        return

    if "account" not in metafunc.fixturenames:
        return

    roles = list(marker.args)
    if not roles:
        raise AccountError("@pytest.mark.accounts 需要至少一个角色名参数")

    accounts = AccountManager.load().get_accounts(roles)
    metafunc.parametrize(
        "account",
        accounts,
        ids=[f"{acc.role}:{acc.username}" for acc in accounts],
    )
