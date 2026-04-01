# MCP Gateway 开发规划

## 项目定位

**目标**：构建一个基于 FastMCP 的通用 MCP 网关服务器，用于封装现有微服务接口，支持单一 Server 对接多个 Agent，每个 Agent 仅能访问其角色对应的 tool 子集。

**核心价值**：无需为每个 Agent 部署独立 MCP Server，通过 role-based access control 实现集中管理。

---

## 架构原理

### 核心机制：Header-Based Role Identification

```
┌─────────────┐     X-Agent-Role: analyst      ┌──────────────────┐
│  Agent A    │ ─────────────────────────────► │                  │
│  (analyst)  │                                │   FastMCP        │
└─────────────┘     X-Agent-Role: trader       │   Gateway        │
┌─────────────┐ ─────────────────────────────► │   Server         │
│  Agent B    │                                │                  │
│  (trader)  │                                │  - tools/list    │
└─────────────┘     X-Agent-Role: risk         │    返回过滤后tools│
┌─────────────┐ ─────────────────────────────► │  - tools/call    │
│  Agent C    │                                │    二次校验       │
│  (risk)    │                                │                  │
└─────────────┘                                └──────────────────┘
                                                        │
                                                        ▼
                                              ┌──────────────────┐
                                              │  实际微服务接口    │
                                              │  (历史遗留系统)    │
                                              └──────────────────┘
```

### 双重安全校验

| 阶段 | 触发时机 | 作用 |
|------|---------|------|
| `tools/list` 过滤 | Agent 获取可用工具列表时 | 防止 LLM 看到不该看到的工具 |
| `tools/call` 校验 | Agent 调用工具时 | 防止绕过 list 直接构造调用 |

---

## 目录结构

```
dev/
├── config.yaml              # Role → tools 映射配置
├── pyproject.toml           # 依赖管理
├── main.py                  # FastMCP 入口 + HTTP Handler
├── config.py                # 配置加载
├── middleware/
│   ├── __init__.py
│   └── tool_filter.py       # Tool 过滤中间件
├── tools/
│   ├── __init__.py
│   └── example_tools.py     # 示例工具 (模拟后端接口)
└── tests/
    ├── __init__.py
    └── test_filter.py       # 过滤逻辑测试 (15/15 通过)
```

---

## 已完成

### M1: 框架骨架 ✅
- [x] 目录结构创建
- [x] `pyproject.toml` 依赖配置
- [x] `config.yaml` Role 配置
- [x] `main.py` FastMCP 初始化 + 自定义 HTTP Handler
- [x] `config.py` 配置加载逻辑

### M2: Tool 过滤中间件 ✅
- [x] `ToolFilter` 类实现
- [x] `tools/list` 根据 role 过滤
- [x] `tools/call` 执行前权限校验
- [x] 单元测试 15/15 通过

### M3: Tool 注册机制 ✅
- [x] 8 个示例 tools 注册
- [x] 验证通过 HTTP 请求测试

### M4: 配置化 ✅
- [x] `config.yaml` 支持
- [x] 支持 `*` 通配符 (admin 全量访问)

---

## 待完成

### M5: 测试与文档
- [ ] 集成测试 (使用 mcp Python SDK)
- [ ] 部署说明

---

## 验证结果

```bash
# 运行测试
conda run -n mcp python -m pytest tests/test_filter.py -v
# 结果: 15 passed

# 启动服务器
conda run -n mcp uvicorn main:app --host 0.0.0.0 --port 8000
```

### HTTP 接口验证

| Role | tools/list | tools/call 权限校验 |
|------|-----------|-------------------|
| `stock-analyst` | 3 tools (search_stock, get_price, get_kline) | ✅ |
| `trade-executor` | 3 tools (send_order, cancel_order, get_position) | ✅ |
| `risk-monitor` | 3 tools (get_position, get_exposure, get_alert) | ✅ |
| `admin` | 8 tools (全部) | ✅ |
| 无 role | [] (空) | ✅ |

---

## 关键设计决策

### 1. 为什么 Server 侧过滤？

Agent 侧过滤 (如只传部分 tools 给 LLM) 是"视觉隔离"，LLM 仍可能通过 prompt injection 尝试调用不在列表中的 tool。Server 侧是**唯一可信执行边界**。

### 2. 为什么需要双重校验？

- `tools/list` 过滤：防误调用 (LLM 看不到不该用的 tool)
- `tools/call` 校验：防绕过攻击 (攻击者直接构造调用请求)

### 3. 为什么用 Header 传 Role？

- 简单直接，适合内网
- 可扩展为 API Key 映射或 JWT Claims

---

## 下一步

1. **接入真实后端微服务**：将 `tools/example_tools.py` 中的 mock 实现替换为真实 HTTP/gRPC 调用
2. **添加更多 Role**：根据业务需求扩展 config.yaml
3. **增强安全性**：支持 API Key 认证代替 Header
4. **监控与日志**：添加请求日志和指标

