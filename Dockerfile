FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    XDG_CONFIG_HOME=/app/storage/epic

# 安装 Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 拷贝完整项目代码与静态资源
COPY . /app

EXPOSE 8000

# 运行时通过 compose 挂载 storage 与媒体缓存目录
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
