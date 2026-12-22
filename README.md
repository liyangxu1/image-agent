# image-agent
图像生成接口以及skill

## 本地开发

后端基于 [FastAPI 官方全栈模板](https://github.com/fastapi/full-stack-fastapi-template/tree/master/backend) 精简，保留了[原模板的 MIT 许可](licenses/fastapi-template-LICENSE)。当前提供健康检查和接口文档，尚未接入图像生成模型。

使用 Python 3.13 或更高版本。项目依赖与开发依赖见 [pyproject.toml](pyproject.toml)。在已具备依赖的环境中，从仓库根目录启动服务。

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload --reload-dir app
```

- [Swagger UI](http://127.0.0.1:8001/docs) 可直接调试接口。
- [ReDoc](http://127.0.0.1:8001/redoc) 用于浏览接口说明。
- [OpenAPI](http://127.0.0.1:8001/api/v1/openapi.json) 提供接口定义。
- [健康检查](http://127.0.0.1:8001/api/v1/utils/health-check/) 正常时返回 `true`。

同一局域网的设备可将地址中的 `127.0.0.1` 换成开发机的局域网 IP。开发服务未启用认证，请仅在可信网络中运行。

## 配置与路由

默认配置可直接启动。需要更改项目名称或接口前缀时，参考 [.env.example](.env.example) 在根目录创建 `.env`，修改后重启服务。系统环境变量优先于文件配置。

在 `app/api/routes/` 下按业务模块新增路由，在 [app/api/main.py](app/api/main.py) 注册。应用入口 [app/main.py](app/main.py) 统一添加 `/api/v1` 前缀。

## 测试与检查

```bash
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```
