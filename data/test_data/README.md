# 测试数据目录

本目录存放**用例级测试数据**，与代码分离，便于维护与扩展。

## 规范

- 每个测试模块一个子目录，例如 `login/`、`home/`
- 数据文件命名：`{场景}.yaml` 或 `{场景}.json`
- 复杂参数建议使用 YAML（支持注释），简单参数可用 JSON

## 示例结构

```
test_data/
├── login/
│   ├── valid_accounts.yaml      # 合法账号数据
│   └── invalid_cases.yaml       # 非法场景数据（错误密码/空用户名等）
└── README.md
```

## 使用方式

在测试中通过 `utils.yaml_utils.YamlUtils.safe_load(...)` 加载，再结合 `@pytest.mark.parametrize` 使用。

```python
from utils.yaml_utils import YamlUtils

cases = YamlUtils.safe_load("data/test_data/login/invalid_cases.yaml")