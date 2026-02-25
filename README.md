# 家族关系查询（qinzi）

基于 MySQL 8 + FastAPI 的家族人员与关系录入、查询，以及「某人所有亲属」的页面查看。

## 功能

- **人员**：增删改查；支持按姓名搜索；出生/逝世日期使用年、月、日分选，便于输入。
- **关系**：配偶、亲生父母、养父母；添加时「从谁」「到谁」为单框输入+下拉选择（输入姓名或 ID 筛选后点选）；关系列表支持按「从谁」姓名筛选；开始/结束日期为年+月+日分选。
- **某人亲属页**：点击人员进入详情，查看其所有亲属（祖先、后代、兄弟姐妹、伯叔姑姨、表亲堂亲等）及具体称呼（如伯伯、叔叔、堂哥、侄孙、伯公等）。

## 技术栈

- **Python 3.10+**
- **FastAPI**：Web 与 API
- **SQLAlchemy 2** + **PyMySQL**：连接 MySQL 8
- **Jinja2**：服务端渲染
- **Bootstrap 5**：页面样式（本地 CSS，JS 可用 CDN）

## 环境准备

1. 已创建 MySQL 8 数据库，并执行建表 SQL（`person`、`relationship`、`family_closure`）。
2. 复制环境变量并填写 MySQL 配置：

```bash
cp .env.example .env
# 编辑 .env：MYSQL_HOST、MYSQL_USER、MYSQL_PASSWORD、MYSQL_DATABASE
```

## 安装与运行

```bash
cd qinzi
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

（可选）若需本地 Bootstrap CSS：

```bash
mkdir -p static/css
curl -sL "https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/css/bootstrap.min.css" -o static/css/bootstrap.min.css
```

浏览器访问：<http://127.0.0.1:8000>。首页会跳转到人员列表；可添加人员、添加关系，点击人名进入某人亲属详情页。

## 部署

生产环境部署说明见 **[docs/deploy.md](docs/deploy.md)**，包含：

- **Docker Compose**：一键启动应用 + MySQL（`docker compose up -d`）
- **Linux 主机部署**：systemd 管理进程 + 可选 Nginx 反向代理与 HTTPS

项目内已提供 `Dockerfile`、`docker-compose.yml` 以及 `deploy/` 下的 systemd、Nginx 示例配置。

## 项目结构（简要）

```
qinzi/
├── main.py              # FastAPI 入口
├── app/
│   ├── database.py      # 数据库连接与 Session
│   ├── models/          # Person、Relationship、FamilyClosure
│   ├── routers/         # persons、relationships 路由
│   ├── services/        # 亲属计算（relative_service）
│   └── schemas.py       # Pydantic 模型
├── templates/           # Jinja2 页面
├── static/              # CSS/JS
├── .env.example         # 环境变量示例
└── requirements.txt
```

## 表结构说明

- **person**：人员（姓名、性别、出生/逝世日期）
- **relationship**：直接关系（from_person → to_person；类型：SPOUSE / BIO_PARENT / ADOPT_PARENT）
- **family_closure**：祖先-后代闭包（ancestor_id, descendant_id, depth），用于预存「谁是谁的祖先/后代」及代数

## 关于 family_closure 表为空

当前实现**未对 `family_closure` 做任何写入或读取**，因此该表会一直为空。

- **亲属如何计算**：祖先、后代、兄弟姐妹、伯叔姑姨、表亲等，均在内存中根据 `relationship` **现场推导**（在 `relative_service` 中沿父母/子女关系做 BFS，上下各最多 3 代），不依赖 `family_closure`。
- **family_closure 的用途**：闭包表用于**预计算**所有「祖先-后代」对并写入数据库，适合数据量大、需用 SQL 直接查「某人的所有祖先/后代」的场景。本系统数据量不大，内存遍历即可，故未实现「在增删改 relationship 时同步维护 family_closure」。
- **若以后要用**：可在添加/修改/删除 BIO_PARENT、ADOPT_PARENT 时增量更新 `family_closure`，并让查询使用或优先使用闭包表。
