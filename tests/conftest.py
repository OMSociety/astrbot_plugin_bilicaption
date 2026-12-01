"""测试环境未安装 AstrBot 时，提供 astrbot.api.logger 的最小替身。"""

import sys
import types

try:
    import astrbot.api  # noqa: F401
except ImportError:
    api = types.ModuleType("astrbot.api")
    # 替身只吞掉日志调用：断言的依据是被调函数的返回值，日志由宿主运行时输出
    api.logger = types.SimpleNamespace(
        debug=lambda *args, **kwargs: None,
        info=lambda *args, **kwargs: None,
        warning=lambda *args, **kwargs: None,
        error=lambda *args, **kwargs: None,
        exception=lambda *args, **kwargs: None,
    )
    pkg = types.ModuleType("astrbot")
    pkg.api = api
    sys.modules["astrbot"] = pkg
    sys.modules["astrbot.api"] = api
