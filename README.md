# image-agent
图像生成接口以及skill

## 本地开发

后端基于 [FastAPI 官方全栈模板](https://github.com/fastapi/full-stack-fastapi-template/tree/master/backend) 精简，保留了[原模板的 MIT 许可](licenses/fastapi-template-LICENSE)。支持从电商参考图反推中英文提示词、按公式改写中文提示词、纯文字生图、带参考图生图和人像精修。

使用 Python 3.13 或更高版本。项目依赖见 [pyproject.toml](pyproject.toml)。在已具备依赖的环境中，从仓库根目录启动服务。

```bash
python -m app
```

开发服务默认监听 `0.0.0.0:8001`，页面和接口共用同一端口。打开根地址会跳转到调试页。需要更换端口时，可直接运行 `python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload --reload-dir app` 并修改 `--port`。

- [图像调试页](http://127.0.0.1:8001/debug) 可上传图片、反推提示词、改写和生图。
- [Swagger UI](http://127.0.0.1:8001/docs) 可直接调用接口。
- [ReDoc](http://127.0.0.1:8001/redoc) 用于浏览接口说明。
- [OpenAPI](http://127.0.0.1:8001/api/v1/openapi.json) 提供接口定义。
- [健康检查](http://127.0.0.1:8001/api/v1/utils/health-check/) 正常时返回 `true`。

同一局域网的设备可访问 `http://<开发机局域网 IP>:8001/`。调试页自动使用当前主机请求接口。其他应用可直接请求 `http://<开发机局域网 IP>:8001/api/v1/` 下的接口。

允许来自本机（`localhost`、`127.0.0.1`、`[::1]`）和私有 IPv4 地址（`10.x.x.x`、`172.16.x.x` 至 `172.31.x.x`、`192.168.x.x`）的 HTTP 或 HTTPS 页面跨域调用。服务未启用认证，调用模型会使用服务端配置的密钥，请仅在可信局域网运行。

## 图像调试页

打开 `/debug`，可单独使用反推、改写、生图或人像精修，也可以从反推开始逐步处理。页面由 FastAPI 直接提供，无需单独启动前端。

- 点击、拖入或粘贴图片（`⌘ V` / `Ctrl V`）。多张图按编号传递，拖动缩略图可调整顺序。点击执行后才会发送图片。
- 反推和改写都可以搜索、选择或手动填写「分析模型」。服务端从 Sub2API 的 `/v1/models?format=codex` 读取当前分组的模型目录。
- 「思考程度」按所选模型显示可用档位。选「模型默认」时省略 `reasoning_effort`，选「关闭 · none」时显式关闭思考。切换到不支持当前档位的模型时恢复默认。目录不可用或手填模型未收录时仍可使用模型默认值。
- 展开「本步提示词」可编辑反推规则、改写公式、输入和已有结果。可复制或恢复原文，编辑不会修改服务端默认文件。
- 反推结果可带入改写或生图。改写后可选择是否同时带入参考图。每一步均由用户手动执行，支持 `⌘ Enter` / `Ctrl Enter`，在提示词编辑区使用此快捷键会收起编辑区。
- 「人像精修」只需上传一张照片，也可从图片生成结果点击「去精修」带入。展开「本步提示词」可查看默认精修规则并编辑补充要求，点击「开始精修」才会提交。
- 生图和精修结果均支持放大、下载和用作参考图。展开「请求与响应」可查看请求参数和返回内容，图片显示文件信息。
- 「历史记录」可回填本页最近 20 次请求的输入和结果。刷新或关闭页面后，草稿与历史记录清空。

## 配置与路由

默认配置可直接启动。需要更改项目名称或接口前缀时，参考 [.env.example](.env.example) 在根目录创建 `.env`，修改后重启服务。系统环境变量优先于文件配置。

在 `app/api/routes/` 下按业务模块新增路由，在 [app/api/main.py](app/api/main.py) 注册。应用入口 [app/main.py](app/main.py) 统一添加 `/api/v1` 前缀。

反推、改写、生图和人像精修共用本机 `.env` 中的 `SUB2API_BASE_URL`（含 `/v1`）和 `SUB2API_API_KEY`。密钥只保存在服务端，健康检查无需配置模型。

## 提示词公式改写

`POST /api/v1/prompts_formula_rewrite` 将原始提示词改写为可直接生图的中文提示词。默认按主体、动作、场景与环境、构图、风格和约束六个方面展开，保留产品的形状、结构、颜色、材质和比例。

| 参数 | 必填 | 用法 |
| --- | --- | --- |
| `original_prompt` | 是 | 原始提示词，可按序号说明各张参考图的用途 |
| `rewrite_prompt` | 否 | 自定义改写指令，填写时替代[默认公式](prompt/prompts_formula_rewrite.md)。省略或留空时读取默认公式，修改文件后下次请求生效 |
| `model` | 否 | 默认使用 `SUB2API_ANALYSIS_MODEL`。指定模型需支持结构化输出，带图时还需支持图片输入 |
| `reasoning_effort` | 否 | 思考程度，如 `high`。可用档位随模型变化，省略或留空使用模型默认值 |
| `image` | 否 | 0–8 张单帧 PNG、JPEG 或 WebP 参考图，每张最大 15 MB。多张图重复提交同名字段，按上传顺序分析 |

纯文字可以提交 JSON 或表单。

```bash
curl --fail --show-error http://127.0.0.1:8001/api/v1/prompts_formula_rewrite \
  -H 'Content-Type: application/json' \
  -d '{"original_prompt":"摄影师在麦田中使用外拍闪光灯拍摄人像，突出灯体和支架连接结构。"}'
```

带图使用 `multipart/form-data`。下例将第一张图作为产品参考，第二张图作为场景参考。

```bash
curl --fail --show-error http://127.0.0.1:8001/api/v1/prompts_formula_rewrite \
  --form-string 'original_prompt=保留第一张图中闪光灯的轮廓、比例、颜色、位置和角度，只把背景换成第二张图中的麦田。' \
  -F 'image=@/path/to/flash.jpg' \
  -F 'image=@/path/to/field.png'
```

成功时只返回 `{"prompt":"改写后的中文提示词"}`。连续改写时，把上一轮的正文和本轮的修改要求一起传入 `original_prompt`。每次请求独立处理，参考图随请求发送给模型，结束后清理临时文件。

## 生图

`POST /api/v1/images_generate` 使用 `multipart/form-data`。成功时直接返回一张图片，下载文件名为 `generated.png`、`generated.jpeg` 或 `generated.webp`。

| 参数 | 必填 | 用法 |
| --- | --- | --- |
| `prompt` | 是 | 非空的生图提示词，原文发送给模型 |
| `image` | 否 | 0–8 张单帧 PNG、JPEG 或 WebP 参考图，每张最大 15 MB。多张图重复使用 `image` 字段，顺序与上传顺序一致 |
| `size` | 否 | 图片尺寸，可指定 `1536x1024` 等宽高，或传 `auto` 让模型选择。省略时无图默认 `1024x1024`，有图按首图比例计算 |
| `quality` | 否 | 图片质量，支持 `auto`、`low`、`medium`、`high`、`xhigh`、`max`，默认 `high` |
| `output_format` | 否 | 输出格式，支持 `png`、`jpeg`、`webp`，默认 `png` |
| `complexity` | 否 | 生成前的规划复杂度，支持 `low`、`medium`、`high`，省略时使用模型默认值 |

**纯文字生图**时省略 `image`，默认请求 1024 × 1024 的方图。

```bash
curl --fail --show-error http://127.0.0.1:8001/api/v1/images_generate \
  --form-string 'prompt=一台黑色相机置于浅灰色无缝背景上，柔和侧光，写实产品摄影' \
  --output camera.png
```

**带图生图**时，指定的 `size` 优先于首图比例。下例使用两张图并指定四个可选参数，单张时只传一个 `image` 即可。

```bash
curl --fail --show-error http://127.0.0.1:8001/api/v1/images_generate \
  --form-string 'prompt=保持第一张图的相机构图和外观，采用第二张图的背景与光线' \
  -F 'image=@/path/to/camera.jpg' \
  -F 'image=@/path/to/scene.png' \
  -F 'size=1536x1024' \
  -F 'quality=high' \
  -F 'output_format=webp' \
  -F 'complexity=medium' \
  --output generated.webp
```

最终像素尺寸由上游模型决定。若上游返回的格式不同，服务端会将原图转为指定格式，不重复生图。转为 JPEG 时透明区域使用白底。

接口固定使用 Sub2API，模型由 `SUB2API_IMAGE_MODEL` 指定，默认为 `gpt-image-2.5-sunburst`。代码保留了显式调用 OpenAI 的方式，当前接口不读取 OpenAI 密钥，也不会自动切换服务商。请求结束后清理服务器临时文件。

参考图为空或过大返回 `413`，提示词、图片数量或格式有误返回 `422`。上游调用或图片异常返回 `502`，配置缺失、限流或服务繁忙返回 `503`。连接中断或超时返回 `504`，上游可能仍在生成，服务不会自动重试。

## 人像精修

`POST /api/v1/images_portrait_retouch` 使用 `multipart/form-data` 上传一张人像照片，直接返回一张精修后的图片。仅上传 `image` 即可使用[默认正向和负面提示词](prompt/images_portrait_retouch.md)，要求保留本人五官、面部轮廓和皮肤纹理，改善瑕疵、肤色与光影。

| 参数 | 必填 | 用法 |
| --- | --- | --- |
| `image` | 是 | 仅限一张单帧 PNG、JPEG 或 WebP 图片，最大 15 MB |
| `prompt` | 否 | 本次补充要求，追加到默认规则之后。省略或留空时仅使用默认规则 |
| `size` | 否 | 省略时按原图比例计算，可指定宽高或传 `auto` 让模型选择 |
| `quality` | 否 | 同[生图](#生图)，默认 `high` |
| `output_format` | 否 | 支持 `png`、`jpeg`、`webp`，默认 `png` |
| `complexity` | 否 | 支持 `low`、`medium`、`high`，省略时使用模型默认值 |

模型由服务端 `SUB2API_IMAGE_MODEL` 指定。每次请求都会重新读取默认提示词，文件缺失、为空或不可读时返回 `503`。照片会发送给上游模型，实际输出尺寸由模型决定。文件下载、临时文件清理及其他错误码与[生图](#生图)一致。

## 提示词反推

`POST /api/v1/prompts_reverse` 使用 `multipart/form-data`。

| 参数 | 必填 | 用法 |
| --- | --- | --- |
| `image` | 是 | 一张单帧 PNG、JPEG 或 WebP 文件，最大 15 MB |
| `model` | 是 | 指定支持图片输入和结构化输出的 Sub2API 模型，例如 `gpt-6.1-sol`。服务不会自动切换模型 |
| `reasoning_effort` | 否 | 思考程度，如 `high`。可用档位随模型变化，省略或留空使用模型默认值 |
| `prompt` | 否 | 本次附加的画面要求，可与 `system_prompt` 一起传入 |
| `system_prompt` | 否 | 仅覆盖本次反推规则。省略、留空或只传空白时读取默认文件 |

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

未指定 `system_prompt` 时，每次请求都会重新读取[固定规则与双语模板](prompt/prompts_reverse.md)，无需重启。用纯文本覆盖规则时，直接返回模型的中英文正文，不再拼接默认开头和禁令。例如在上面的命令中增加 `--form-string 'system_prompt=用中英文描述产品结构和布光，重点保留金属纹理。'`。

如需自定义固定开头和结尾，可把完整规则文件作为表单文本传入，例如 `-F 'system_prompt=</path/to/rules.md'`。保留文件末尾的 JSON 代码块和每种语言各一个 `{content}` 占位符。服务端将模型正文填入本次模板。模板格式有误会返回 `422`。

参考图会发送给指定的 [Sub2API 视觉模型](app/services/sub2api.py) 分析，请求结束后清理本机临时文件。图片为空或超过限制返回 `413`，参数或图片无效返回 `422`，上游调用或输出异常返回 `502`，配置缺失、限流或服务繁忙返回 `503`。
