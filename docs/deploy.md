# 部署方案

本文档提供两种部署方式：**Docker Compose**（推荐）与 **Linux 主机直接部署**。生产环境建议使用 Nginx 做反向代理并配置 HTTPS。

---

## 一、方式一：Docker Compose（推荐）

适合快速上线、环境一致、便于迁移。应用与 MySQL 可一并编排。

### 1. 前置条件

- 已安装 [Docker](https://docs.docker.com/engine/install/) 与 [Docker Compose](https://docs.docker.com/compose/install/)
- 如需对外 80/443，确保端口未被占用

### 2. 使用项目内 Compose 一键启动

```bash
cd qinzi
cp .env.example .env
# 编辑 .env：至少修改 MYSQL_PASSWORD；若只用容器内 MySQL，MYSQL_HOST 保持 mysql 即可
docker compose up -d
```

- 应用默认暴露 **8000** 端口，MySQL 不对外（仅容器内访问）。
- **首次部署**：MySQL 容器会创建空库，需导入建表 SQL 后再使用应用。用 `< file.sql` 重定向时**无法交互输入密码**（stdin 已被 SQL 占用），必须在命令里传密码。在**项目根目录**执行：
  ```bash
  # 先加载 .env 中的密码到当前 shell，再导入（密码不要有空格或特殊字符）
  export $(grep -v '^#' .env | xargs)
  docker compose exec -T mysql mysql -u root -p"$MYSQL_PASSWORD" qinzi < qinzi.sql
  ```
  若不想用 .env，可把 `$MYSQL_PASSWORD` 换成你在 compose 里为 root 设置的密码（与 .env 里 MYSQL_PASSWORD 一致）。
- 访问：`http://服务器IP:8000`

### 3. 仅部署应用、MySQL 使用已有服务

若 MySQL 已在其他主机或容器中运行：

1. 在 `docker-compose.yml` 中注释或删除 `mysql` 服务及相关依赖。
2. 在 `.env` 中设置：
   - `MYSQL_HOST=实际 MySQL 地址`
   - `MYSQL_PORT`、`MYSQL_USER`、`MYSQL_PASSWORD`、`MYSQL_DATABASE`

再执行：

```bash
docker compose up -d
```

### 4. 数据库初始化与数据持久化（同一台机、数据库在容器内）

**“初始化”的边界**（只发生一次）：

| 阶段 | 谁在做 | 做什么 |
|------|--------|--------|
| 第一次 `docker compose up` | Docker | 创建命名卷 `mysql_data`，挂到 MySQL 容器的 `/var/lib/mysql` |
| 第一次 MySQL 启动 | MySQL 镜像 | 初始化系统库、创建空库（如 `qinzi`），**不会**自动建你的表 |
| 你需要做一次 | 人工/脚本 | 在 `qinzi` 库里执行建表 SQL（`person`、`relationship`、`family_closure`） |

之后只要**不删卷**，MySQL 的数据都在卷里，重启、再次 `docker compose up` 都是**用同一份数据**，旧数据会保留。

**初始化导入**
docker compose exec -T mysql mysql -u root -p'xxxxxx' qinzi < qinzi-2026-02-25-10-47-25.sql

**再次运行时数据是否还在**：

- `docker compose down` 再 `docker compose up -d`：**只删容器，不删卷** → 数据**还在**。
- `docker compose down -v`：**会删掉卷 `mysql_data`** → 下次启动 MySQL 相当于**全新初始化**，旧数据**会没**。

结论：数据库在容器内、用命名卷时，**“初始化”只发生在第一次启动且你执行建表 SQL 的那次**；之后同一台机上反复启停容器，只要不用 `-v` 删卷，旧数据都还在。

### 5. 更新已部署的代码（改代码后如何上线）

两种方式二选一即可。

**方式 A：服务器上拉代码再构建（不用镜像仓库）**

改完代码推送到 Git 后，在服务器上执行：

```bash
cd qinzi
git pull
docker compose build app
docker compose up -d
```

应用会按新代码重新 build 并启动，MySQL 不动，数据仍在。适合单机部署、没有用镜像仓库时。

**方式 B：本地打镜像 → 推送到仓库 → 服务器拉取再运行**

适合有多台服务器或希望“构建在本地/CI，服务器只拉现成镜像”的场景。需要有一个镜像仓库（Docker Hub、阿里云 ACR、GitHub Container Registry 等）。

1. **本地**：构建并推送镜像（把 `你的仓库` 换成实际地址，如 `docker.io/你的用户名/qinzi` 或 `registry.cn-hangzhou.aliyuncs.com/你的命名空间/qinzi`）
   ```bash
   docker build -t 你的仓库/qinzi:latest .
   docker push 你的仓库/qinzi:latest
   ```
2. **服务器**：让 compose 用镜像而不是本地 build。在部署目录建 `docker-compose.override.yml`（或改现有 compose），让 `app` 使用 `image` 且去掉 `build`，例如：
   ```yaml
   services:
     app:
       image: 你的仓库/qinzi:latest
       # 不要 build: .
   ```
   然后每次更新时在服务器执行：
   ```bash
   docker compose pull
   docker compose up -d
   ```

**小结**：不改代码时只需 `docker compose up -d` 即可。改代码后，要么在服务器上 `git pull` + `docker compose build app` + `docker compose up -d`（方式 A），要么本地 build 并 push 到仓库，服务器上 `docker compose pull` + `docker compose up -d`（方式 B）。不能“本地 build 一个镜像、服务器直接拉”而不经过仓库——服务器只能从镜像仓库拉取，不能从你本机拉。

### 6. 常用命令

```bash
docker compose up -d      # 后台启动
docker compose logs -f    # 查看日志
docker compose down       # 停止并删除容器（不删数据卷）
docker compose down -v    # 停止并删除容器和卷（会清空数据库）
docker compose build app && docker compose up -d   # 重新构建应用并启动
```

---

## 二、方式二：Linux 主机直接部署

适合已有 Linux 服务器、希望直接跑进程、由 systemd 管理的场景。

### 1. 前置条件

- Linux 服务器（如 Ubuntu 22.04 / Debian 12 / CentOS 7+）
- Python 3.10+
- MySQL 8（本机或远程均可）
- 可选：Nginx（反向代理、静态资源、HTTPS）

### 2. 部署步骤

#### 2.1 安装依赖与代码

```bash
# 以 Ubuntu 为例
sudo apt update
sudo apt install -y python3 python3-pip python3-venv  # 或 python3.10 等

cd /opt   # 或你的部署目录
sudo git clone <你的仓库地址> qinzi
cd qinzi
```

#### 2.2 虚拟环境与依赖

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# 生产环境可用：pip install gunicorn && pip install -r requirements.txt
```

#### 2.3 环境变量

```bash
cp .env.example .env
# 编辑 .env，填写 MYSQL_HOST / MYSQL_USER / MYSQL_PASSWORD / MYSQL_DATABASE
nano .env
```

#### 2.4 使用 systemd 管理进程

将 `deploy/qinzi.service` 复制到 systemd 并启动：

```bash
sudo cp deploy/qinzi.service /etc/systemd/system/
# 若代码不在 /opt/qinzi，请编辑 Unit 中的 WorkingDirectory / ExecStart
sudo systemctl daemon-reload
sudo systemctl enable qinzi
sudo systemctl start qinzi
sudo systemctl status qinzi
```

应用默认监听 `127.0.0.1:8000`，仅本机可访问，由 Nginx 反向代理对外。

#### 2.5 可选：Nginx 反向代理

若需通过 80/443 对外、配置 HTTPS，可使用 `deploy/nginx.conf.example`：

```bash
sudo cp deploy/nginx.conf.example /etc/nginx/sites-available/qinzi
# 修改 server_name、SSL 证书路径等
sudo ln -s /etc/nginx/sites-available/qinzi /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

证书可使用 Let’s Encrypt（如 `certbot`）自动申请。

---

## 三、生产环境建议

| 项 | 建议 |
|----|------|
| **进程** | 使用 Gunicorn + Uvicorn worker（见下方命令），或多 worker 的 uvicorn |
| **反向代理** | 使用 Nginx 做反向代理、静态文件、限流与 HTTPS |
| **HTTPS** | 使用 Let’s Encrypt 等证书，强制 HTTPS |
| **数据库** | 独立 MySQL，定期备份；强密码、限制访问 IP |
| **日志** | 将 uvicorn/gunicorn 日志输出到文件或集中日志系统 |
| **防火墙** | 仅开放 80/443，应用端口不直接对外 |

### Gunicorn 启动示例（主机部署）

```bash
# 需先：pip install gunicorn
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker -b 127.0.0.1:8000
```

---

## 四、架构示意

```
                    [ 用户 ]
                        |
                        v
              [ Nginx :80 / :443 ]
                        |
                        v
              [ FastAPI (uvicorn/gunicorn) :8000 ]
                        |
                        v
              [ MySQL 8 ]
```

---

## 五、故障排查

- **应用无法连接 MySQL**：检查 `.env` 中 `MYSQL_HOST`、端口、账号密码；若 Docker 内访问宿主机 MySQL，宿主机用 `127.0.0.1` 无效，需用宿主机 IP 或 `host.docker.internal`（部分环境支持）。
- **502 Bad Gateway**：多为 Nginx 无法连到后端 8000 端口，检查应用是否在运行（`systemctl status qinzi` 或 `docker compose ps`）、是否监听 `127.0.0.1:8000`。
- **静态/页面异常**：确认 Nginx 中 `location /static` 指向正确目录，或由 FastAPI 挂载的 `/static` 正常提供。
