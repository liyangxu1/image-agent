// 各步骤的输入和结果独立保存。历史记录复用 File，不把图片转成文本。
export const steps = {
  reverse: {
    title: "反推", action: "反推提示词", endpoint: "prompts_reverse",
    help: "上传参考图后，在这里查看中英文提示词",
    limit: 1, inputs: ["system_prompt", "prompt"], outputs: ["prompt_zh", "prompt_en"],
  },
  rewrite: {
    title: "改写", action: "改写提示词", endpoint: "prompts_formula_rewrite",
    help: "输入原始提示词后，在这里查看改写结果",
    limit: 8, inputs: ["rewrite_prompt", "original_prompt"], outputs: ["rewritten"],
  },
  generate: {
    title: "生成", action: "生成图片", endpoint: "images_generate",
    help: "输入提示词，可选 0–8 张参考图，生成后在这里查看图片",
    limit: 8, inputs: ["prompt"], outputs: [], imageName: "generated",
  },
  retouch: {
    title: "精修", action: "开始精修", endpoint: "images_portrait_retouch",
    help: "上传一张人像照片，精修后在这里查看图片",
    limit: 1, inputs: ["prompt"], outputs: [], imageName: "retouched",
  },
}

export const reverseModes = {
  standard: { title: "标准反推", hint: "提取主体和光影，忽略文字、字标和小图。" },
  faithful: { title: "定稿还原", hint: "保留定稿的分区、字标、光影和留白。" },
}

export function createStep(id, config, mode = "standard") {
  const imageInputs = { prompt: "", size: "", pixels: "", quality: "high", output_format: "png", complexity: "" }
  const inputs = {
    reverse: { mode, model: config.model, reasoning_effort: "", prompt: "", system_prompt: "" },
    rewrite: { model: "", reasoning_effort: "", original_prompt: "", rewrite_prompt: "" },
    generate: imageInputs,
    retouch: imageInputs,
  }[id]
  return {
    id, ...steps[id], url: config.api + "/" + steps[id].endpoint,
    values: { ...inputs }, originals: { ...inputs }, files: [], carry: mode !== "faithful",
    pending: false, last: null,
  }
}

export function switchReverseMode(step, config, mode) {
  // 共用参考图和分析参数，分别保留各模式的规则草稿，避免混用禁令。
  const next = createStep("reverse", config, mode)
  const { model, reasoning_effort, prompt, system_prompt } = step.values
  next.rulesByMode = { ...step.rulesByMode, [step.values.mode]: system_prompt }
  Object.assign(next.values, { model, reasoning_effort, prompt, system_prompt: next.rulesByMode[mode] || "" })
  next.files = step.files
  return next
}

export function ready(step) {
  const values = step.values
  if (step.id === "reverse") return step.files.length === 1 && !!values.model.trim()
  if (step.id === "retouch") return step.files.length === 1
  if (step.id === "rewrite") return !!values.original_prompt.trim()
  return !!values.prompt.trim()
}

function parameters(step) {
  const entries = { ...step.values }
  for (const key of step.outputs) delete entries[key]
  if (entries.size === "custom") entries.size = entries.pixels.replace(/\s/g, "").replace(/[×X]/, "x")
  delete entries.pixels
  return Object.fromEntries(Object.entries(entries).filter(([, value]) => value.trim()))
}

export function metadata(file) {
  return { name: file.name, type: file.type, size: file.size }
}

export function describe(step) {
  const params = parameters(step)
  if (step.files.length) params.image = step.files.map(metadata)
  return params
}

export function snapshot(step) {
  return {
    id: step.id, values: { ...step.values }, files: [...step.files], carry: step.carry,
    params: describe(step), time: Date.now(), status: 0, elapsed: 0, response: null,
  }
}

function message(error) {
  const detail = error?.detail
  if (Array.isArray(detail)) {
    return detail.map(item => [item.loc?.slice(1).join("."), item.msg].filter(Boolean).join(" · ")).join("，")
  }
  return detail?.message || (typeof detail === "string" && detail) || "服务未返回有效结果"
}

export async function execute(step, record) {
  const data = new FormData()
  for (const [key, value] of Object.entries(parameters(step))) data.append(key, value)
  for (const file of record.files) data.append("image", file)
  const start = performance.now()
  try {
    const res = await fetch(step.url, { method: "POST", body: data })
    record.status = res.status
    if (!res.ok || !step.imageName) {
      const json = await res.json().catch(() => null)
      record.response = json
      if (!res.ok || !json) {
        record.error = message(json)
      } else if (step.id === "reverse") {
        record.output = { prompt_zh: json.prompt_zh, prompt_en: json.prompt_en }
      } else {
        record.output = { rewritten: json.prompt }
      }
    } else {
      const blob = await res.blob()
      const ext = blob.type.split("/")[1]
      if (!["png", "jpeg", "webp"].includes(ext)) {
        record.error = "未收到可预览的图片"
        return
      }
      const file = new File([blob], step.imageName + "." + ext, { type: blob.type })
      const bitmap = await createImageBitmap(file)
      record.response = { ...metadata(file), width: bitmap.width, height: bitmap.height }
      bitmap.close()
      record.file = file
    }
  } catch {
    record.error = record.status ? "无法读取响应内容" : "连接中断，服务端可能仍在处理。请确认后再执行。"
  } finally {
    record.elapsed = (performance.now() - start) / 1000
  }
}

export function applyResult(step, record) {
  step.last = record
  for (const key of step.outputs) {
    step.values[key] = step.originals[key] = record.output?.[key] || ""
  }
}

export function fromRecord(config, record) {
  const step = createStep(record.id, config, record.values.mode)
  Object.assign(step.values, record.values)
  if (step.id === "rewrite") step.originals.original_prompt = step.values.original_prompt
  if (step.id === "generate") step.originals.prompt = step.values.prompt
  step.files = [...record.files]
  step.carry = record.carry
  applyResult(step, record)
  return step
}
