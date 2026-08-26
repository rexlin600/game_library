FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    XDG_CONFIG_HOME=/app/storage/epic

# 安装 Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 拷贝完整项目代码与静态资源
COPY . /app

# 暴露端口
EXPOSE 8000

# 启动一体化服务
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
