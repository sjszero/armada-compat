"""Validate Decky RPC arguments before initialization or job side effects."""

import inspect
import re
from functools import wraps
from pathlib import PurePosixPath

from .common import appid as canonical_appid
from .component_catalog import COMPONENTS
from .tools import MIRRORS, SOURCES

COMPONENT_ACTIONS = {
    "component-install": "install",
    "component-remove": "remove",
    "component-verify": "verify",
}


def validate_rpc(*, check=None, **validators):
    def decorate(function):
        signature = inspect.signature(function)

        @wraps(function)
        async def validated(*args, **kwargs):
            try:
                bound = signature.bind(*args, **kwargs)
                bound.apply_defaults()
                for name, validator in validators.items():
                    bound.arguments[name] = validator(bound.arguments[name])
                if check:
                    check(bound.arguments)
            except (TypeError, ValueError) as error:
                return {"ok": False, "error": str(error)}
            return await function(*bound.args, **bound.kwargs)

        return validated

    return decorate


def appid(value):
    if type(value) not in (str, int):
        raise ValueError("无效的游戏 AppID")
    return canonical_appid(value)


def optional(validator):
    return lambda value: "" if value == "" else validator(value)


def choice(values, message):
    def validate(value):
        if not isinstance(value, str) or value not in values:
            raise ValueError(message)
        return value

    return validate


source_id = choice(SOURCES, "未知或已移交 Armada Store 的工具来源")
component_id = choice(COMPONENTS, "未知组件")
job_kind = choice(
    ("install", "verify", "repair", "export", *COMPONENT_ACTIONS), "未知任务"
)
download_route = choice(
    ("", "github", *(route["id"] for route in MIRRORS)), "未知的优先下载地址"
)
export_mode = choice(("minimal", "full"), "未知日志导出模式")


def asset_id(value):
    if type(value) not in (str, int) or not re.fullmatch(
        r"[1-9][0-9]{0,19}", str(value)
    ):
        raise ValueError("无效的 Release 资源 ID")
    if int(value) > 2**64 - 1:
        raise ValueError("无效的 Release 资源 ID")
    return str(value)


def tool_id(value):
    # IDs come from inventory and are absolute paths, never caller-selected relative paths.
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 4096
        or any(ord(char) < 32 or ord(char) == 127 for char in value)
    ):
        raise ValueError("无效的工具 ID")
    path = PurePosixPath(value)
    if not path.is_absolute() or ".." in path.parts or str(path) != value:
        raise ValueError("无效的工具 ID")
    return value


def job_parameters(arguments):
    kind = arguments["kind"]
    required = {
        "install": ("source", "asset_id"),
        "verify": ("tool_id",),
        "repair": ("tool_id",),
        **{action: ("appid", "component_id") for action in COMPONENT_ACTIONS},
    }
    for name in required.get(kind, ()):
        if not arguments[name]:
            raise ValueError("任务缺少参数：" + name)
