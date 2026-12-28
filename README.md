# image-agent

## 启动方式

使用 Python 3.13 或更高版本，安装 [pyproject.toml](pyproject.toml) 中声明的依赖。

参考 [.env.example](.env.example) 在项目根目录的 `.env` 中填写 `SUB2API_BASE_URL`（含 `/v1`）和 `SUB2API_API_KEY`。

在项目根目录运行以下命令启动服务。

```bash
python -m app
```

服务默认监听 `0.0.0.0:8001`。本机访问 [http://127.0.0.1:8001/](http://127.0.0.1:8001/)，同一局域网内的设备使用 `http://<主机局域网 IP>:8001/`。

## 接口列表

| 方法 | 默认路径 | 功能 |
| --- | --- | --- |
| `POST` | `/api/v1/prompts_reverse` | 从一张参考图反推中英文提示词，支持标准反推和定稿还原 |
| `POST` | `/api/v1/prompts_formula_rewrite` | 按默认或自定义公式将原始提示词改写为中文生图提示词 |
| `POST` | `/api/v1/scene_decision` | 结合参考图、产品资料和策划内容，分析场景、配色、布光、构图和风格 |
| `POST` | `/api/v1/images_generate` | 根据提示词和可选参考图生成一张图片 |
| `POST` | `/api/v1/images_portrait_retouch` | 精修一张人像照片，可补充精修要求 |
| `GET` | `/api/v1/utils/health-check/` | 获取服务状态 |
