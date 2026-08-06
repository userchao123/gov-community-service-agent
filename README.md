<img width="1910" height="915" alt="44bdfe77cfdc63e53a7a21f301055bd1" src="https://github.com/user-attachments/assets/486e854b-2bb0-4ada-9e4d-47e1745b2fc3" /><img width="1910" height="915" alt="30728f4f8ee2e1178ebe90f30bf2832c" src="https://github.com/user-attachments/assets/805d70af-5f4d-4d0e-9950-6a067da211bc" /># 苏州某社区政务服务多智能体咨询系统

>  | 基于 LangGraph + MCP + 双层记忆 + 三层知识库的智能政务客服系统

## 一、项目简介

本项目是一个面向苏州某政务服务场景的智能客服预研系统，采用**多智能体协作架构**，包含 3 个专业 Agent，为群众提供政策咨询、办件查询、预约服务、办事指引、投诉受理等全方位政务服务。
##  项目截图
<img width="1910" height="915" alt="a3571cb7d4873d728d9cb2caf33b7903" src="https://github.com/user-attachments/assets/bf6eb6ea-25ba-4e8f-8c7b-438cc3a9c30a" />
<img width="1910" height="915" alt="30728f4f8ee2e1178ebe90f30bf2832c" src="https://github.com/user-attachments/assets/56639aca-ee3f-4bba-95f8-c60c9bcd4aaf" />
<img width="1910" height="915" alt="2972e66d3abe75dde4ebe8a1bbd71cc7" src="https://github.com/user-attachments/assets/feaf0842-ae9b-4a44-b1f3-09af4e2115b9" />
<img width="1910" height="915" alt="2719521d7d745fdb52e0ffa79c512367" src="https://github.com/user-attachments/assets/96228eb5-44a0-4062-bd68-c9cf9ec21cde" />
<img width="1910" height="915" alt="44bdfe77cfdc63e53a7a21f301055bd1" src="https://github.com/user-attachments/assets/028d9150-3ed6-4629-b26a-1742b4674ae7" />



### 核心特性

- **多智能体协作**：Orchestrator 路由 + 3 个 ReAct Agent（PolicyGuide / Record / Service）
- **双层记忆系统**：Redis 短期对话记忆 + Milvus 向量长期偏好记忆（LLM 自动提取用户画像）
- **三层知识库**：向量文档检索（RAG）+ Neo4j 知识图谱 + MySQL 业务数据库（MCP）
- **流式对话**：SSE（Server-Sent Events）流式返回，打字机效果
- **语义缓存**：L1 精确匹配 + L1 语义相似度匹配，减少重复 LLM 调用
- **安全鉴权**：MCP 工具调用强制注入 user_id，防止越权查询

## 二、技术架构

```
┌──────────────────────────────────────────────────────────────────┐
│                        Frontend (Vue3 + Vite)                      │
│                    Element Plus + Marked + SSE                     │
└──────────────────────────────┬───────────────────────────────────┘
                               │ HTTP/SSE (port 5001)
┌──────────────────────────────▼───────────────────────────────────┐
│                    Backend (FastAPI + Uvicorn)                     │
│                    lifespan: init_agent_system()                   │
└──────────────────────────────┬───────────────────────────────────┘
                               │
┌──────────────────────────────▼───────────────────────────────────┐
│                    LangGraph State Machine                         │
│  ┌──────────────┐                                                │
│  │ Orchestrator │──Route──► policy_guide_agent ──► END           │
│  │   (Router)   │──Route──► record_agent ──► END                 │
│  │              │──Route──► record_agent ──► service_agent       │
│  └──────────────┘              (biz workflow handoff)             │
└──────────────────────────────┬───────────────────────────────────┘
                               │
        ┌──────────────────────┼──────────────────────┐
        ▼                      ▼                      ▼
┌───────────────┐    ┌───────────────┐    ┌───────────────┐
│   Memory       │    │   Knowledge    │    │   MCP Tools   │
│  ┌───────────┐ │    │  ┌───────────┐ │    │  ┌───────────┐│
│  │ Redis     │ │    │  │ Milvus    │ │    │  │FastMCP    ││
│  │ (Short)   │ │    │  │ (RAG)     │ │    │  │Server     ││
│  └───────────┘ │    │  └───────────┘ │    │  └───────────┘│
│  ┌───────────┐ │    │  ┌───────────┐ │    │  ┌───────────┐│
│  │ Milvus    │ │    │  │ Neo4j     │ │    │  │ MySQL     ││
│  │ (Long)    │ │    │  │ (Graph)   │ │    │  │(via MCP)  ││
│  └───────────┘ │    │  └───────────┘ │    │  └───────────┘│
└───────────────┘    └───────────────┘    └───────────────┘
```

## 三、系统架构图（Mermaid）

```mermaid
graph TB
    subgraph Frontend["前端层"]
        Vue["Vue3 + Vite + Element Plus"]
    end

    subgraph Backend["后端服务层"]
        FastAPI["FastAPI (port 5001)"]
        LG["LangGraph State Machine"]
    end

    subgraph Agents["智能体层"]
        O["Orchestrator<br/>路由编排器"]
        PG["PolicyGuideAgent<br/>政策咨询+办事指引"]
        R["RecordAgent<br/>办件查询"]
        S["ServiceAgent<br/>预约+投诉+转人工"]
    end

    subgraph Memory["记忆系统"]
        Redis["Redis<br/>短期记忆"]
        Milvus_User["Milvus<br/>长期偏好"]
    end

    subgraph Knowledge["知识库三层架构"]
        Milvus_RAG["Milvus<br/>文档向量检索<br/>39篇办事指南"]
        Neo4j["Neo4j<br/>知识图谱<br/>110节点180关系"]
        MySQL["MySQL<br/>业务数据库<br/>办件/预约/工单"]
    end

    subgraph MCP["MCP 工具层"]
        MCP_Srv["GovServiceMCPServer<br/>5个政务工具"]
    end

    Vue -->|"SSE Stream"| FastAPI
    FastAPI --> LG
    LG --> O
    O -->|"路由分发"| PG
    O -->|"路由分发"| R
    O -->|"业务工作流"| R
    R -->|"State Handoff"| S

    PG --> Milvus_RAG
    PG --> Neo4j
    R --> MCP_Srv
    S --> MCP_Srv
    MCP_Srv --> MySQL

    LG --> Memory
    Memory --> Redis
    Memory --> Milvus_User

    style Frontend fill:#e1f5fe
    style Backend fill:#fff3e0
    style Agents fill:#e8f5e9
    style Memory fill:#fce4ec
    style Knowledge fill:#f3e5f5
    style MCP fill:#e0f2f1
```

## 四、核心模块说明

### 4.1 Agent 系统

| Agent | 类名 | 职责 | 核心工具 |
|-------|------|------|---------|
| 政策咨询+办事指引 | `PolicyGuideAgentNode` | 政策规定、办理条件、材料清单、FAQ 解答 | `query_knowledge_graph`, `search_policy_docs` |
| 办件查询 | `RecordAgentNode` | 个人办件进度、预约记录查询 | `query_user_biz` |
| 综合服务 | `ServiceAgentNode` | 预约、投诉工单、转人工 | `create_biz`, `pre_check_materials`, `get_available_services` |

### 4.2 记忆系统

- **短期记忆（Redis）**：按 `user_id:session_id` 隔离存储最近对话，TTL 30 分钟自动过期，超过阈值自动压缩
- **长期记忆（Milvus）**：LLM 自动提取用户偏好，向量化存储，三层记忆架构（核心画像+前置召回+长尾查询）

### 4.3 三层知识库

| 层级 | 存储 | 内容 | 检索方式 |
|------|------|------|---------|
| 文档层 | Milvus | 39 篇苏州政务办事指南（679子块/130父块） | 语义检索 + BM25 + RRF融合 + bge-reranker重排 |
| 图谱层 | Neo4j | 110节点/195关系（部门→事项→材料→窗口） | GraphCypherQAChain（LLM 生成 Cypher） |
| 业务层 | MySQL | 办件记录、预约、投诉工单 | MCP 工具查询（SQL + 安全鉴权） |

### 4.4 MCP 工具列表

| 工具 | 功能 | 数据源 |
|------|------|--------|
| `get_available_services` | 获取可预约事项列表 | 内存目录 |
| `pre_check_materials` | 用户材料预审对比 | 内存目录 |
| `query_user_biz` | 统一查询办件/预约记录（type参数区分） | MySQL |
| `create_biz` | 统一创建预约/投诉/转人工工单（type参数区分） | 模拟生成 |
| `query_user_history` | 查询用户历史办件详情 | MySQL |

## 五、项目结构

```
cloud_agent/
├── agent/                          # 智能体核心
│   ├── agents/                     # Agent 实现
│   │   ├── orchestrator.py         # 路由编排器
│   │   ├── policy_guide_agent.py   # 政策咨询+办事指引 Agent
│   │   ├── record_agent.py         # 办件查询 Agent
│   │   └── service_agent.py        # 预约+投诉+转人工 Agent
│   ├── core/
│   │   ├── workflow/               # LangGraph 状态机
│   │   │   ├── state.py            # 全局状态定义
│   │   │   └── graph_manager.py    # 工作流图组装
│   │   ├── memory/                 # 双层记忆
│   │   │   ├── memory_manager.py   # 记忆管理器
│   │   │   ├── short_term.py       # Redis 短期记忆
│   │   │   ├── long_term.py        # Milvus 长期记忆
│   │   │   └── preference_extractor.py  # LLM 偏好提取
│   │   ├── graph/                  # 知识图谱
│   │   ├── retrieval/              # 检索增强（元数据过滤/RRF/重排）
│   │   ├── resilience/             # 限流/熔断/降级
│   │   ├── cache/                  # 缓存预热/两级缓存
│   │   └── observability/          # 可观测性
│   ├── tools/
│   │   ├── vector_tool.py          # 文档向量检索 (Milvus RAG)
│   │   └── graph_tool.py           # 知识图谱查询 (Neo4j)
│   ├── mcp_servers/
│   │   └── gov_service_server.py   # 政务服务 MCP Server
│   ├── config/
│   │   ├── settings.py             # 配置管理
│   │   └── mcp_servers.json        # MCP 服务配置
│   └── main.py                     # CLI 入口
├── app/                            # FastAPI 后端
│   ├── app_main.py                 # API 入口
│   ├── router/chat.py              # SSE 流式路由
│   ├── service/chat_service.py     # 对话服务
│   ├── schemas/chat.py             # 请求/响应模型
│   ├── infra/cache.py              # 语义缓存
│   └── preload_cache.py            # 缓存预热
├── front/cloud_agent/              # Vue3 前端
│   └── src/App.vue                 # 主界面
├── mock_data/                      # 39 篇政务办事指南
├── database/                       # 数据库初始化脚本
│   ├── init_gov_data.sql           # MySQL 建表+数据 (163条)
│   └── init_gov_graph.cypher       # Neo4j 知识图谱 (110节点)
├── test/
│   └── gov_test_cases.json         # 40 个测试用例
└── README.md
```

## 六、快速启动指南

### 环境要求

- Python 3.10+
- Node.js 20+
- Redis（短期记忆）
- Milvus（向量检索 + 长期记忆，可使用 milvus-lite 替代）
- Neo4j（知识图谱，可选，不可用时自动降级为关键词搜索）
- MySQL（业务数据，可选，不可用时业务查询功能不可用）

### 1. 安装依赖

```bash
# Python 依赖
cd agent
pip install -r requirements.txt
pip install fastapi uvicorn

# 前端依赖
cd front/cloud_agent
npm install
```

### 2. 配置环境变量

编辑 `agent/.env`，填入实际的数据库连接信息：

```bash
DASHSCOPE_API_KEY=your_api_key      # 阿里云百炼 API Key（必需）
REDIS_URL=redis://localhost:6379     # Redis 连接（可选）
MILVUS_HOST=localhost                # Milvus 地址（可选）
NEO4J_URI=bolt://localhost:7687      # Neo4j 地址（可选）
MYSQL_HOST=localhost                 # MySQL 地址（可选）
```

### 3. 初始化数据库（可选但推荐）

```bash
# MySQL: 导入业务数据
mysql -u root -p < database/init_gov_data.sql

# Neo4j: 导入知识图谱
cat database/init_gov_graph.cypher | cypher-shell -u neo4j -p password

# Milvus: 向量化知识库文档（需要启动 Milvus 后执行）
# 通过 rag_ingest 脚本将 mock_data/ 下的文档向量化存入 Milvus
```

### 4. 启动服务

```bash
# 终端 1: 启动 Milvus Lite（如无不需独立部署）
python -m milvus_lite server --data-dir ./milvus_data --port 19530

# 终端 2: 启动 FastAPI 后端
cd app
python -m uvicorn app_main:app --host 0.0.0.0 --port 5001

# 终端 3: 启动前端
cd front/cloud_agent
npm run dev
```

### 5. 访问系统

浏览器访问 `http://localhost:5176`

## 七、技术栈

| 层次 | 技术 | 用途 |
|------|------|------|
| 前端 | Vue 3 + Vite + Element Plus + TypeScript | 聊天界面 |
| 后端 | FastAPI + Uvicorn | HTTP/SSE 服务 |
| Agent 框架 | LangGraph (StateGraph) | 多 Agent 编排 |
| Agent 模式 | create_react_agent (LangGraph) | ReAct 推理循环 |
| 工具协议 | MCP (Model Context Protocol) | 标准化工具接口 |
| LLM | 阿里云百炼 (qwen-plus) | 路由决策 + 回答生成 |
| Embedding | DashScope text-embedding-v2 (1536维) | 文档向量化 |
| 短期记忆 | Redis | 对话历史缓存 |
| 长期记忆 | Milvus | 用户画像向量存储 |
| 向量检索 | Milvus | RAG 文档检索 |
| 知识图谱 | Neo4j | 结构化关系查询 |
| 业务数据库 | MySQL | 办件/预约/工单数据 |
| 语义缓存 | Milvus + DashScope | L1 精确+L1 语义匹配 |

## 八、项目 Roadmap

### Phase 1（当前已完成）

- [x] 3 个 ReAct Agent（政策咨询+办事指引 / 办件查询 / 预约+投诉+转人工）
- [x] LangGraph 多 Agent 编排（含投诉协同工作流）
- [x] MCP 工具框架（7 个政务工具）
- [x] 双层记忆系统（Redis + Milvus）
- [x] 三层知识库（文档向量检索 + 知识图谱 + 业务数据库）
- [x] 语义缓存（L1 精确 + L1 语义相似度）
- [x] SSE 流式对话
- [x] 39 篇苏州政务办事指南
- [x] MySQL 业务数据初始化脚本
- [x] Neo4j 知识图谱初始化脚本
- [x] 40 个测试用例

### Phase 2（规划中）

- [ ] **对接统一身份认证**：接入苏州某政务服务统一身份认证平台（苏服办账号体系），实现真实用户鉴权
- [ ] **全量事项同步**：对接江苏省政务服务事项库 API，自动同步 2000+ 事项的最新信息
- [ ] **人工坐席对接**：实现智能客服无法解答时自动转接人工坐席，支持工单流转
- [ ] **多轮对话优化**：增强上下文理解能力，支持复杂多轮咨询场景
- [ ] **大模型升级**：评测并接入更强大的开源/商业大模型，提升回答质量
- [ ] **数据分析看板**：构建管理员后台，统计高频问题、用户满意度、Agent 路由准确率
- [ ] **语音交互**：集成语音识别（ASR）+ 语音合成（TTS），支持电话渠道接入
- [ ] **多语言支持**：增加英文、日文、韩文等多语言政务服务

### Phase 3（远期规划）

- [ ] **跨市通办**：扩展支持江苏省内跨市政务服务咨询
- [ ] **智能预审**：基于 AI 的材料预审，自动判断材料完整性、合规性
- [ ] **主动服务**：基于用户画像的主动消息推送（证件到期提醒、新政策通知等）
- [ ] **个性化推荐**：根据用户历史办件记录，智能推荐关联事项

## 九、许可证

本项目为预研项目，仅供学习和研究使用。
