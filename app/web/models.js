import { $, icon } from "./ui.js"

const input = $("#model")
const list = $("#models")
const toggle = $("#model-toggle")
const picker = $(".model-picker")
const effort = $("#reasoning-effort")
const effortLabels = {
  none: "关闭", minimal: "最低", low: "低", medium: "中", high: "高", xhigh: "超高", max: "最高",
}
let catalog = []
let defaultId, pointed
let filter = ""
let hint = "正在读取模型列表…"

function description(model) {
  if (!model?.efforts?.length) return "可直接输入模型名"
  return "可选思考程度 " + model.efforts.join(" / ")
}

function selectedId() {
  return input.value.trim() || (document.body.dataset.step === "rewrite" ? defaultId : "")
}

export function syncEfforts(value = effort.value) {
  const id = selectedId()
  const levels = catalog.find(model => model.id === id)?.efforts || []
  effort.replaceChildren(
    new Option("模型默认", ""),
    ...levels.map(level => new Option(effortLabels[level] + " · " + level, level)),
  )
  effort.disabled = !levels.length
  effort.title = levels.length ? "选择模型默认时不指定思考程度" : "未获取到可选档位，使用模型默认值"
  effort.value = levels.includes(value) ? value : ""
  // 同步清除当前步骤不再适用的档位，避免提交时沿用旧值。
  if (value !== effort.value) effort.dispatchEvent(new Event("input", { bubbles: true }))
}

function highlight(option) {
  pointed?.classList.remove("pointed")
  pointed = option
  if (pointed) {
    pointed.classList.add("pointed")
    input.setAttribute("aria-activedescendant", pointed.id)
    pointed.scrollIntoView({ block: "nearest" })
  } else {
    input.removeAttribute("aria-activedescendant")
  }
}

export function closeModels() {
  highlight(null)
  list.hidden = true
  input.setAttribute("aria-expanded", "false")
  input.title = description(catalog.find(model => model.id === selectedId()))
}

function choose(id) {
  input.value = id
  input.dispatchEvent(new Event("input", { bubbles: true }))
  closeModels()
}

function showModels(query = "") {
  filter = query.trim().toLowerCase()
  const selected = selectedId()
  const matches = catalog.filter(model => model.id.toLowerCase().includes(filter))
  const options = matches.map((model, index) => {
    const item = document.createElement("div")
    item.id = "model-option-" + index
    item.setAttribute("role", "option")
    item.setAttribute("aria-selected", model.id === selected)
    item.title = description(model)
    item.textContent = model.id
    if (model.id === defaultId) {
      const badge = document.createElement("small")
      badge.textContent = "默认"
      item.append(badge)
    }
    if (model.id === selected) item.append(icon("Check"))
    item.onclick = () => choose(model.id)
    return item
  })
  list.replaceChildren(...options)
  if (hint || !options.length) {
    const status = document.createElement("p")
    status.className = "hint"
    status.textContent = hint || "没有匹配项，可直接使用输入的模型名"
    list.append(status)
  }
  const bounds = input.getBoundingClientRect()
  list.classList.toggle("below", bounds.top < innerHeight - bounds.bottom)
  list.hidden = false
  input.setAttribute("aria-expanded", "true")
  list.scrollTop = 0
  highlight(list.querySelector('[aria-selected="true"]') || (filter ? options[0] : null))
}

// 默认模型固定在首位，其他模型按版本降序，同版本按名称排列。
function version(id) {
  const match = id.match(/^gpt-(\d+(?:\.\d+)?)/)
  return match?.[1] || "0"
}

export async function loadModels(id) {
  defaultId = id
  catalog = [{ id }]
  try {
    const response = await fetch("/debug/models")
    if (!response.ok) throw new Error()
    const models = await response.json()
    const others = models.filter(model => model.id !== id)
    others.sort((a, b) => version(b.id).localeCompare(version(a.id), "en", { numeric: true }) || a.id.localeCompare(b.id))
    catalog = [models.find(model => model.id === id) || { id }, ...others]
    hint = models.length ? "" : "目录没有匹配的模型，可直接输入模型名"
  } catch {
    hint = "模型目录暂不可用，可使用默认模型或手动输入"
  }
  syncEfforts()
  if (list.hidden) closeModels()
  else showModels(filter)
}

input.addEventListener("click", () => {
  if (list.hidden) input.select()
  showModels()
})
input.addEventListener("input", () => {
  syncEfforts()
  showModels(input.value)
})
picker.addEventListener("keydown", event => {
  if (event.isComposing) return
  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault()
    if (list.hidden) showModels()
    const down = event.key === "ArrowDown"
    const next = down ? pointed?.nextElementSibling : pointed?.previousElementSibling
    const items = list.querySelectorAll('[role="option"]')
    highlight(next?.matches('[role="option"]') ? next : items[down ? 0 : items.length - 1])
  } else if (event.key === "Enter" && !list.hidden && !event.ctrlKey && !event.metaKey) {
    event.preventDefault()
    if (pointed) pointed.click()
    else closeModels()
  } else if (event.key === "Tab" || event.key === "Escape") {
    if (event.key === "Escape" && !list.hidden) event.stopPropagation()
    closeModels()
  }
})
toggle.onclick = () => list.hidden ? showModels() : closeModels()
document.addEventListener("pointerdown", event => {
  if (!list.hidden && !picker.contains(event.target)) closeModels()
})
