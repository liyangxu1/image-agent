# image-agent
图像生成接口以及skill

## 本地开发

后端基于 [FastAPI 官方全栈模板](https://github.com/fastapi/full-stack-fastapi-template/tree/master/backend) 精简，保留了[原模板的 MIT 许可](licenses/fastapi-template-LICENSE)。当前支持从单张电商参考图反推中英文绘图提示词，并提供健康检查和接口文档。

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

## 提示词反推

`POST /api/v1/prompts_reverse` 使用 `multipart/form-data`。在本机 `.env` 中配置 `SUB2API_BASE_URL`（含 `/v1`）和 `SUB2API_API_KEY`。密钥只保存在服务端，健康检查无需这些配置。

| 参数 | 必填 | 用法 |
| --- | --- | --- |
| `image` | 是 | 一张单帧 PNG、JPEG 或 WebP 文件，最大 15 MB |
| `model` | 是 | 指定支持图片输入和结构化输出的 Sub2API 模型，例如 `gpt-6.1-sol`。服务不会自动切换模型 |
| `prompt` | 否 | 仅补充需要调整的画面细节。省略、留空或只传空白均使用默认规则 |

将命令中的文件路径换成实际参考图路径即可调用。移除最后的 `prompt` 参数即可使用默认规则。

```bash
curl http://127.0.0.1:8001/api/v1/prompts_reverse \
  -F 'image=@/path/to/product.jpg' \
  -F 'model=gpt-6.1-sol' \
  --form-string 'prompt=背景换成纯白无影背景，光影改成暖金色自然光'
```

成功时返回中文提示词和 Midjourney 英文提示词。

```json
{
  "prompt_zh": "8K超写实电商产品摄影，黑色相机正面居中，镜片呈深蓝色反光，纯白无影背景，暖金色自然光，画面无任何文字、logo、箭头、标注、数字、小插图，无多余装饰元素",
  "prompt_en": "8K ultra-realistic e-commerce product photography, a centered black camera viewed from the front, deep blue reflections on the lens, pure white seamless background, warm golden natural light, no text, logos, arrows, labels, numbers or extra graphics"
}
```

[固定规则与双语模板](prompt/prompts_reverse.md) 每次请求都会重新读取，修改后无需重启。保留文件末尾的 JSON 代码块和每种语言各一个 `{content}` 占位符。服务端将模型返回的正文填入模板，确保固定开头和禁令各出现一次。

参考图会发送给指定的 [Sub2API 视觉模型](app/services/sub2api.py) 分析，请求结束后清理本机临时文件。图片为空或超过限制返回 `413`，参数或图片无效返回 `422`，上游调用或输出异常返回 `502`，配置缺失、限流或服务繁忙返回 `503`。
