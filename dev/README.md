# MCP Gateway

基于 FastMCP 的 MCP 网关服务器，支持单一 Server 对接多个 Agent，实现 per-agent tool 级别的访问控制。

## 核心特性

### 1. Per-Agent Tool 过滤

同一个 MCP Server，根据请求携带的 `X-Agent-Role` Header，动态返回不同的工具列表：

| Agent Role | 可用工具 |
|------------|---------|
| `stock-analyst` | search_stock, get_price, get_kline |
| `trade-executor` | send_order, cancel_order, get_position |
| `risk-monitor` | get_position, get_exposure, get_alert |
| `admin` | 全部工具 |

### 2. 双重安全校验

| 阶段 | 作用 |
|------|------|
| `tools/list` | LLM 只能看到白名单内的工具，不会尝试调用其他的 |
| `tools/call` | 即使绕过 UI 直接构造请求，也会二次校验权限 |

### 3. 架构简洁

```
┌─────────────────────────────────────────────────────┐
│                     Agent 层 (LangChain4j)          │
│  Agent A (role=analyst)    Agent B (role=trader)   │
└─────────────────────┬───────────────────────────────┘
                      │ X-Agent-Role Header
                      ▼
┌─────────────────────────────────────────────────────┐
│              ToolFilterMiddleware                    │
│   - initialize 握手                                  │
│   - tools/list 过滤（根据 role 返回白名单）          │
│   - tools/call 校验（权限二次验证）                  │
│   - 其他方法透传到 FastMCP                          │
└─────────────────────┬───────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────┐
│                 FastMCP Server                       │
│   - Tool 注册与管理                                  │
│   - Tool 执行                                        │
│   - 保留完整 MCP 协议能力（streaming 等）            │
└─────────────────────────────────────────────────────┘
```

### 4. 微服务封装

通过注册 Tool 函数，可将现有的 HTTP/gRPC 微服务接口封装为 MCP Tools，Agent 无需关心后端接口细节。

## 快速开始

### 1. 安装依赖

```bash
conda run -n mcp pip install -r requirements.txt
# 或使用 pyproject.toml
pip install -e .
```

### 2. 启动服务

```bash
cd dev
conda run -n mcp uvicorn main:app --host 0.0.0.0 --port 8000
```

### 3. 调用示例

```powershell
# 1. 健康检查
Invoke-RestMethod http://localhost:8000/health

# 2. MCP 握手
Invoke-RestMethod http://localhost:8000/mcp -Method Post `
  -Headers @{"X-Agent-Role"="stock-analyst"} `
  -Body '{"jsonrpc":"2.0","id":0,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{}}}'

# 3. 获取工具列表（根据 role 过滤）
Invoke-RestMethod http://localhost:8000/mcp -Method Post `
  -Headers @{"X-Agent-Role"="stock-analyst"} `
  -Body '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'

# 4. 调用工具
Invoke-RestMethod http://localhost:8000/mcp -Method Post `
  -Headers @{"X-Agent-Role"="stock-analyst"} `
  -Body '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"search_stock","arguments":{"keyword":"招商银行"}}}'
```

## 配置说明

### Role 配置 (config.yaml)

```yaml
roles:
  stock-analyst:
    allowed_tools:
      - search_stock
      - get_price
      - get_kline

  trade-executor:
    allowed_tools:
      - send_order
      - cancel_order
      - get_position

  risk-monitor:
    allowed_tools:
      - get_position
      - get_exposure
      - get_alert

  admin:
    allowed_tools: "*"   # 通配符 = 全部工具
```

### 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `MCP_CONFIG_PATH` | `config.yaml` | 配置文件路径 |
| `MCP_HOST` | `0.0.0.0` | 监听地址 |
| `MCP_PORT` | `8000` | 监听端口 |

## 目录结构

```
dev/
├── config.yaml              # Role → tools 映射配置
├── pyproject.toml           # 依赖管理
├── main.py                  # FastMCP 入口 + Middleware
├── config.py                # 配置加载
├── middleware/
│   └── tool_filter.py       # Tool 过滤逻辑
├── tools/
│   └── example_tools.py     # 示例工具 (可替换为真实微服务调用)
└── tests/
    └── test_filter.py       # 单元测试 (15/15 通过)
```

## 测试

```bash
# 单元测试
conda run -n mcp python -m pytest tests/test_filter.py -v

# 集成测试
conda run -n mcp python test_server.py
```

## 设计亮点

### 1. Server 侧过滤是唯一可信边界

Agent 侧过滤（只传部分 tools 给 LLM）是"视觉隔离"，LLM 仍可能通过 prompt injection 尝试调用不在列表中的 tool。Server 侧过滤是**唯一可信的执行边界**。

### 2. Middleware 模式保留 FastMCP 完整能力

通过 `BaseHTTPMiddleware` 包装 FastMMQ 的 ASGI App，只拦截 `tools/list` 和 `tools/call`，其他方法透传。这样可以继续获得 FastMCP 后续版本的能力升级（streaming tool result、进度通知等）。

### 3. 启动时缓存 Tools

Tools 是静态注册的，启动时缓存一次，全局复用，避免每次请求都重新获取。

### 4. 类型安全的 Result 处理

使用 `isinstance(item, TextContent/ImageContent)` 处理 tool 返回值，而非脆弱的 duck typing。

## 扩展指南

### 添加新的 Tool

在 `main.py` 的 `create_mcp_server()` 中添加：

```python
@mcp.tool()
def my_new_tool(param1: str, param2: int) -> dict:
    """工具描述"""
    # 调用微服务或执行业务逻辑
    return {"result": "..."}
```

### 添加新的 Role

在 `config.yaml` 中添加：

```yaml
roles:
  new-role:
    allowed_tools:
      - tool_a
      - tool_b
```

### 对接真实微服务

将 `tools/example_tools.py` 中的 mock 实现替换为真实的 HTTP 调用：

```python
import httpx

async def search_stock(keyword: str) -> dict:
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"http://microservice/api/stocks/search",
            params={"keyword": keyword}
        )
        return response.json()
```

## License

MIT
