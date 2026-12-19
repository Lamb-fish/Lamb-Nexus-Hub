FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -r -m hub && install -d -m 700 -o hub -g hub /home/hub/column-keys
USER hub
