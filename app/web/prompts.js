import { $, all, copy, notify } from "./ui.js"

const fields = {
  system_prompt: "反推规则", prompt_zh: "中文结果", prompt_en: "英文结果",
  original_prompt: "原始提示词", rewrite_prompt: "改写公式", rewritten: "改写结果",
  retouch_rules: "默认精修规则",
}
const editor = $("#editor")
const toggle = $("#toggle")
const text = $("#full-text")
const tabs = $("#prompt-tabs")
const restore = $("#restore")
let step, config, current, changed, send

function defaultText(key) {
  if (key === "system_prompt") return step.values.mode === "faithful" ? config.reverse_faithful : config.reverse
  if (key === "rewrite_prompt") return config.formula
  if (key === "retouch_rules") return config.retouch
  return ""
}

function name(key) {
  if (key === "prompt" && step.id === "retouch") return "补充要求"
  return fields[key] || (step.id === "reverse" ? "附加要求" : "生图提示词")
}

function modified(key) {
  return step.values[key] !== step.originals[key]
}

function availableFields() {
  // 精修规则由服务端读取，仅供查看，不作为请求参数。
  if (step.id === "retouch") return [...step.inputs, "retouch_rules"]
  return step.last?.output ? [...step.inputs, ...step.outputs] : step.inputs
}

function refresh() {
  $("#changed").hidden = !availableFields().some(modified)
  if (editor.hidden) return
  for (const tab of tabs.children) {
    tab.setAttribute("aria-pressed", tab.dataset.key === current)
    tab.classList.toggle("changed", modified(tab.dataset.key))
  }
  $("#length").textContent = Array.from(text.value).length + " 字"
  restore.disabled = !modified(current) && text.value === (step.originals[current] || defaultText(current))
  $("#copy-field").disabled = !text.value
  $("#send-text").disabled = !text.value.trim()
}

function sync(key, value, source) {
  // 紧凑表单留空表示使用默认规则，展开时直接显示规则全文。
  const fallback = defaultText(key)
  step.values[key] = fallback && value.trim() === fallback ? "" : value
  for (const input of all("[data-field]")) {
    if (input.dataset.field === key && input !== source) input.value = step.values[key]
  }
  if (!editor.hidden && current === key && source !== text) text.value = step.values[key] || fallback
  refresh()
  changed()
}

function selectField(key) {
  current = key
  const isRule = key === "system_prompt" || key === "rewrite_prompt"
  const isExtra = key === "prompt" && (step.id === "reverse" || step.id === "retouch")
  const isOutput = step.outputs.includes(key)
  const readOnly = key === "retouch_rules"
  text.readOnly = restore.hidden = readOnly
  text.setAttribute("aria-label", (readOnly ? "查看" : "编辑") + name(key))
  text.value = step.values[key] || defaultText(key)
  text.placeholder = readOnly ? "默认精修规则暂不可用" : isRule ? "输入本次规则，留空使用默认文件" : "输入" + name(key)
  text.scrollTop = 0
  text.setSelectionRange(0, 0)
  if (readOnly) {
    $("#scope").textContent = "默认规则只读，补充要求会追加在规则之后"
  } else if (key === "system_prompt") {
    $("#scope").textContent = "仅覆盖当前模式的规则，不修改默认文件"
  } else if (isRule) {
    $("#scope").textContent = "仅本次调试生效，不修改默认文件"
  } else {
    $("#scope").textContent = isOutput ? "下一步将使用编辑后的提示词" : "与表单输入同步"
  }
  $("#restore span").textContent = isRule ? "恢复默认" : isExtra ? "清空" : "恢复原文"
  $("#send-text").hidden = !isOutput
  refresh()
}

export function openEditor(key) {
  editor.hidden = false
  $("#results").hidden = true
  toggle.setAttribute("aria-expanded", "true")
  const keys = availableFields()
  tabs.replaceChildren(...keys.map(field => {
    const tab = document.createElement("button")
    tab.textContent = name(field)
    tab.dataset.key = field
    tab.onclick = () => selectField(field)
    return tab
  }))
  selectField(key || keys[0])
}

export function closeEditor() {
  editor.hidden = true
  $("#results").hidden = false
  toggle.setAttribute("aria-expanded", "false")
}

export function bindPrompts(workspace, defaults, onChange, onSend) {
  step = workspace
  config = defaults
  changed = onChange
  send = onSend
  closeEditor()
  for (const input of all("[data-field]")) {
    const key = input.dataset.field
    input.value = step.values[key] ?? ""
    input.oninput = () => sync(key, input.value, input)
    if (input.closest("#results")) input.readOnly = step.pending
  }
  toggle.disabled = step.pending
  refresh()
}

toggle.onclick = () => editor.hidden ? openEditor() : closeEditor()
$("#done").onclick = () => {
  closeEditor()
  toggle.focus({ preventScroll: true })
}
$("#view-formula").onclick = () => {
  openEditor("rewrite_prompt")
  editor.scrollIntoView({ block: "nearest" })
}
$("#copy-field").onclick = () => copy(text.value)
$("#send-text").onclick = () => send("generate", current)
text.oninput = () => sync(current, text.value, text)
restore.onclick = () => {
  sync(current, step.originals[current])
  selectField(current)
  notify("已" + $("#restore span").textContent)
}
for (const control of all("[data-copy]")) {
  control.onclick = () => copy(step.values[control.dataset.copy])
}
