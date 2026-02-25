# 生产部署用镜像
FROM python:3.11-slim

WORKDIR /app

# 系统依赖（可选，如需编译某些包可取消注释）
# RUN apt-get update && apt-get install -y --no-install-recommends gcc && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 非 root 运行（可选）
# RUN useradd -m appuser && chown -R appuser /app
# USER appuser

EXPOSE 8000

# 生产可用多 worker：-w 4 -k uvicorn.workers.UvicornWorker（需安装 gunicorn）
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
