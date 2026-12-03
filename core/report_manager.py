"""Allure 结果、附件、环境信息与 CLI 报告生成。"""

from datetime import datetime
from importlib.metadata import version
import os
from pathlib import Path
import platform
import shutil
import subprocess
from typing import Mapping, Optional
from urllib.parse import urlsplit
from uuid import uuid4

import allure

from core.config_manager import Settings
from core.logger import get_logger
from utils.path_utils import PROJECT_ROOT

logger = get_logger()

# 步骤优先使用 with step("静态业务描述")，避免装饰器自动记录密码参数。
step = allure.step
title = allure.title
description = allure.description


class ReportError(RuntimeError):
    """报告生成异常。"""


class ReportManager:
    """报告失败应由调用方处理，不改变原始测试执行结果。"""

    def __init__(self, results_dir: str | Path) -> None:
        self.results_dir = self.resolve_path(results_dir)

    @staticmethod
    def resolve_path(path: str | Path) -> Path:
        path = Path(path).expanduser()
        return (path if path.is_absolute() else PROJECT_ROOT / path).resolve()

    def archive_results(self) -> Optional[Path]:
        """归档旧结果并创建空目录，保留历史文件而非直接删除。"""
        protected = {PROJECT_ROOT, PROJECT_ROOT / "reports", Path.home(), Path("/")}
        if self.results_dir in protected or self.results_dir in PROJECT_ROOT.parents:
            raise ReportError("不能将项目根目录或系统目录作为结果清理目标")
        archive = None
        if self.results_dir.exists() and any(self.results_dir.iterdir()):
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            archive = self.results_dir.with_name(
                f"{self.results_dir.name}-archive-{stamp}-{uuid4().hex[:8]}"
            )
            self.results_dir.rename(archive)
        self.results_dir.mkdir(parents=True, exist_ok=True)
        return archive

    @staticmethod
    def _property(value: object) -> str:
        """Java properties 使用 Unicode 转义，防止换行注入。"""
        text = str(value).replace("\\", "\\\\")
        text = text.replace("\n", "\\n").replace("\r", "\\r")
        text = text.replace("=", "\\=").replace(":", "\\:")
        text = text.replace("\t", "\\t").replace("\f", "\\f").replace(" ", "\\ ")
        encoded = text.encode("utf-16-be")
        units = [int.from_bytes(encoded[i:i + 2], "big") for i in range(0, len(encoded), 2)]
        return "".join(chr(unit) if 32 <= unit < 127 else f"\\u{unit:04x}" for unit in units)

    def write_environment(self, values: Mapping[str, object]) -> Path:
        self.results_dir.mkdir(parents=True, exist_ok=True)
        target = self.results_dir / "environment.properties"
        temporary = target.with_name(f".{target.name}.{uuid4().hex}.tmp")
        try:
            temporary.write_text(
                "".join(f"{self._property(k)}={self._property(v)}\n" for k, v in values.items()),
                encoding="ascii",
            )
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
        return target

    def write_settings(
        self, settings: Settings, browser: str, headless: bool,
    ) -> Path:
        url = urlsplit(settings.base_url)
        # 只报告站点 origin，不写 URL 凭据、查询参数或完整配置。
        host = url.hostname or ""
        if ":" in host:
            host = f"[{host}]"
        origin = f"{url.scheme}://{host}"
        if url.port:
            origin += f":{url.port}"
        return self.write_environment({
            "Environment": settings.env,
            "BaseURL": origin,
            "Browser": browser,
            "Headless": str(headless).lower(),
            "Python": platform.python_version(),
            "Platform": platform.system(),
            "Playwright": version("playwright"),
            "Pytest": version("pytest"),
        })

    @staticmethod
    def attach_file(path: str | Path, kind: str, name: str) -> bool:
        types = {
            "png": (allure.attachment_type.PNG, "png"),
            "html": (allure.attachment_type.HTML, "html"),
            "trace": ("application/zip", "zip"),
        }
        try:
            attachment_type, extension = types[kind]
            allure.attach.file(
                str(path), name=name,
                attachment_type=attachment_type, extension=extension,
            )
            return True
        except Exception as exc:
            logger.warning(f"Allure 附件挂载失败: kind={kind}, error={exc}")
            return False

    @staticmethod
    def attach_error(text: str, phase: str) -> None:
        try:
            allure.attach(
                text, name=f"{phase} 错误日志",
                attachment_type=allure.attachment_type.TEXT,
            )
        except Exception as exc:
            logger.warning(f"Allure 错误日志挂载失败: {exc}")

    def generate(self, output_dir: str | Path, clean: bool = False) -> Path:
        output = self.resolve_path(output_dir)
        if not self.results_dir.is_dir() or not any(self.results_dir.glob("*-result.json")):
            raise ReportError(f"没有 Allure 测试结果: {self.results_dir}")
        if output == self.results_dir or output in self.results_dir.parents or self.results_dir in output.parents:
            raise ReportError("报告输出目录与结果目录不能相同或相互包含")
        if (
            clean and output.is_dir() and any(output.iterdir())
            and not (output / "index.html").is_file()
        ):
            raise ReportError("拒绝清理不含 index.html 的非空目录")
        executable = self.find_cli()
        args = [executable, "generate", str(self.results_dir), "-o", str(output)]
        if clean:
            args.append("--clean")
        try:
            subprocess.run(
                args, check=True, timeout=180, capture_output=True, text=True,
                env=self.command_environment(),
            )
        except (OSError, subprocess.SubprocessError) as exc:
            details = getattr(exc, "stderr", "") or str(exc)
            raise ReportError(f"Allure 报告生成失败: {details}") from exc
        if not (output / "index.html").is_file():
            raise ReportError("Allure CLI 未生成 index.html")
        return output

    @staticmethod
    def find_cli() -> str:
        local = PROJECT_ROOT / ".tools/allure/bin/allure"
        executable = shutil.which("allure")
        if executable:
            return executable
        if local.is_file():
            return str(local)
        raise ReportError("未找到 Allure CLI，请安装后重试")

    @staticmethod
    def command_environment() -> dict[str, str]:
        env = os.environ.copy()
        local_java = PROJECT_ROOT / ".tools/java/Contents/Home"
        if not env.get("JAVA_HOME") and (local_java / "bin/java").is_file():
            env["JAVA_HOME"] = str(local_java)
        return env

    @staticmethod
    def open_report(output_dir: str | Path) -> None:
        output = ReportManager.resolve_path(output_dir)
        executable = ReportManager.find_cli()
        if not (output / "index.html").is_file():
            raise ReportError("打开报告需要 Allure CLI 以及已生成的 index.html")
        # CLI 会启动本地 HTTP 服务；仅在用户显式 --open 时运行。
        subprocess.run(
            [executable, "open", str(output)], check=True,
            env=ReportManager.command_environment(),
        )
