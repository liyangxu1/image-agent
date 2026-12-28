import { $, all, icon, notify, readableSize, shortcut, showImage } from "./ui.js"
import { applyResult, createStep, describe, execute, fromRecord, ready, reverseModes, snapshot, steps, switchReverseMode } from "./workflow.js"
import { bindPrompts, closeEditor, openEditor } from "./prompts.js"
import { addImages, renderImages } from "./images.js"
import { closeModels, loadModels, syncEfforts } from "./models.js"

const work = {}
const history = []
let active, config, outputURL
const run = $("#run")
const details = $("#details")

function updateInputs() {
  run.disabled = active.pending || !ready(active)
  $("#custom-size").hidden = active.values.size !== "custom"
  if (details.open && !active.last) showDetails()
}

function showDetails() {
  const last = active.last
  const format = data => JSON.stringify(data, null, 2)
  $("#request").textContent = format(last?.params || describe(active))
  $("#response").textContent = active.pending ? "等待响应…" : last ? format(last.response || { error: last.error }) : "尚未发送请求"
}

function setElapsed() {
  const last = active.last
  const seconds = active.pending ? (Date.now() - last.time) / 1000 : last.elapsed
  const code = active.pending ? "处理中" : last.status === 200 && !last.error ? "200 OK" : last.status || "连接失败"
  $("#status").textContent = code + "  ·  " + seconds.toFixed(1) + " s"
}

function showResult() {
  const { id, last, pending } = active
  if (outputURL) {
    URL.revokeObjectURL(outputURL)
    outputURL = null
    $("#output-image").removeAttribute("src")
    $("#download").removeAttribute("href")
  }
  const success = last && !pending && !last.error
  $("#status").hidden = !last
  $("#status").className = pending ? "busy" : last?.error ? "failed" : "success"
  if (last) setElapsed()
  $("#empty").hidden = !!last && !pending
  $("#empty h3").textContent = pending ? active.title + "中…" : "等待" + active.title
  $("#empty p").textContent = pending ? "可切换到其他步骤，结果会保留在本页" : active.help
  $("#error").hidden = !last?.error || pending
  $("#error p").textContent = last?.error || ""
  $("#bilingual").hidden = !(success && id === "reverse")
  $("#copy-all").hidden = $("#rewritten").hidden = !(success && id === "rewrite")
  $("#output-tools").hidden = $("#generated").hidden = !(success && last.file)
  if (success && last.file) {
    outputURL = URL.createObjectURL(last.file)
    const label = id === "retouch" ? "精修后的图片" : "生成的图片"
    $("#photo").setAttribute("aria-label", "放大查看" + label)
    $("#output-image").alt = label
    $("#output-image").src = outputURL
    $("#download").href = outputURL
    $("#download").download = last.file.name
    const { width, height, type, size } = last.response
    $("#image-info").textContent = [width + " × " + height, type.split("/")[1].toUpperCase(), readableSize(size)].join("  ·  ")
  }
  $("#endpoint").textContent = "POST " + active.url
  showDetails()
}

function display(step) {
  active = step
  document.body.dataset.step = step.id
  for (const tab of all("nav [data-step]")) {
    if (tab.dataset.step === step.id) tab.setAttribute("aria-current", "page")
    else tab.removeAttribute("aria-current")
  }
  for (const el of all("[data-for]")) el.hidden = !el.dataset.for.split(" ").includes(step.id)
  $("#settings-title").textContent = step.title + "设置"
  $("#result-title").textContent = step.title + "结果"
  $("#inputs").disabled = $("#reset").disabled = step.pending
  $("#run span").textContent = step.pending ? step.title + "中…" : step.action
  $("#run svg").replaceWith(icon(step.pending ? "LoaderCircle" : "Sparkles"))
  $("#run").classList.toggle("running", step.pending)
  $("#carry").checked = step.carry
  if (step.id === "reverse") {
    const mode = step.values.mode
    for (const option of all('input[name="mode"]')) option.checked = option.value === mode
    $("#mode-hint").textContent = reverseModes[mode].hint
    $("#reverse-carry-label").hidden = mode !== "faithful"
    $("#reverse-carry").checked = step.carry
  }
  bindPrompts(step, config, updateInputs, transfer)
  closeModels()
  if ("reasoning_effort" in step.values) syncEfforts(step.values.reasoning_effort)
  renderImages(step, updateInputs)
  showResult()
  updateInputs()
}

function switchTo(step) {
  details.open = false
  display(step)
  window.scrollTo(0, 0)
}

function transfer(id, key) {
  const value = active.values[key]
  if (!value.trim()) return notify("请先填写提示词")
  const target = work[id]
  if (target.pending) return notify("目标接口正在执行，请稍后再试")
  const input = id === "generate" ? "prompt" : "original_prompt"
  const files = active.carry ? active.files : []
  if ((target.values[input] && target.values[input] !== value) || target.files.length) {
    if (!confirm("目标页已有内容，覆盖提示词和参考图吗？")) return
  }
  target.values[input] = target.originals[input] = value
  target.files = [...files]
  target.last = null
  switchTo(target)
  notify(files.length ? "已带入提示词和参考图" : "已带入提示词")
}

async function submit() {
  const step = active
  if (!step || step.pending || !ready(step)) return
  if (step.values.size === "custom" && !/^[1-9]\d*\s*[xX×]\s*[1-9]\d*$/.test(step.values.pixels.trim())) {
    $("#pixels").focus()
    return notify("请输入有效的宽 × 高，例如 1536x1024")
  }
  const record = snapshot(step)
  step.pending = true
  step.last = record
  display(step)
  const timer = setInterval(() => { if (active === step) setElapsed() }, 200)
  await execute(step, record)
  clearInterval(timer)
  step.pending = false
  applyResult(step, record)
  history.unshift(record)
  if (history.length > 20) history.pop()
  if ($("#records").open) showHistory()
  if (active === step) {
    display(step)
    if (matchMedia("(max-width: 800px)").matches) $(".workspace").scrollIntoView({ block: "start" })
  } else notify(step.title + (record.error ? "失败，请查看详情" : "已完成"))
}

function showHistory() {
  const entries = $("#entries")
  entries.replaceChildren()
  $("#clear").disabled = !history.length
  if (!history.length) entries.textContent = "暂无历史记录"
  for (const item of history) {
    const entry = document.createElement("button")
    const header = document.createElement("strong")
    const action = item.id === "reverse" ? reverseModes[item.values.mode].title : steps[item.id].action
    header.textContent = action + " · " + (item.error ? "失败" : "成功") + " · " + item.elapsed.toFixed(1) + " s"
    const hint = document.createElement("span")
    const when = new Date(item.time).toLocaleTimeString("zh-CN")
    const label = item.params.original_prompt || item.params.prompt || item.files[0]?.name || ""
    hint.textContent = when + " · " + item.files.length + " 张参考图 · " + label
    entry.append(header, hint)
    entry.title = "回填参数和结果"
    entry.disabled = work[item.id].pending
    entry.onclick = () => {
      if (work[item.id].pending || !confirm("用这次记录回填对应页面的输入和结果？")) return
      $("#records").close()
      work[item.id] = fromRecord(config, item)
      switchTo(work[item.id])
    }
    entries.append(entry)
  }
}

async function checkHealth() {
  const status = $("#health")
  try {
    const response = await fetch(config.api + "/utils/health-check/", { cache: "no-store", signal: AbortSignal.timeout(5000) })
    if (!response.ok || await response.json() !== true) throw new Error()
    status.className = "success"
    status.lastElementChild.textContent = "服务正常"
  } catch {
    status.className = "failed"
    status.lastElementChild.textContent = "连接失败"
  }
}

async function init() {
  const response = await fetch("/debug/config", { cache: "no-store" })
  if (!response.ok) throw new Error()
  config = await response.json()
  loadModels(config.model)
  for (const id of Object.keys(steps)) work[id] = createStep(id, config)
  display(work.reverse)
  checkHealth()
  setInterval(() => { if (!document.hidden) checkHealth() }, 60000)
}

for (const el of all("[data-icon]")) el.replaceWith(icon(el.dataset.icon))
for (const tab of all("nav button")) tab.onclick = () => { if (active) switchTo(work[tab.dataset.step]) }
for (const option of all('input[name="mode"]')) {
  option.onchange = () => {
    if (!option.checked || active.id !== "reverse" || active.pending || option.value === active.values.mode) return
    const editing = !$("#editor").hidden
    work.reverse = switchReverseMode(active, config, option.value)
    display(work.reverse)
    if (editing) openEditor("system_prompt")
  }
}
$("#run kbd").textContent = shortcut + " ↵"
$("#health").onclick = () => config ? checkHealth() : location.reload()
$("#reset").onclick = () => {
  if (!active || active.pending) return
  work[active.id] = createStep(active.id, config)
  switchTo(work[active.id])
}
$("#settings").onsubmit = event => { event.preventDefault(); submit() }
$("#to-rewrite").onclick = () => transfer("rewrite", "prompt_zh")
$("#to-generate").onclick = () => transfer("generate", "prompt_zh")
$("#use-rewrite").onclick = () => transfer("generate", "rewritten")
$("#to-retouch").onclick = () => {
  const target = work.retouch
  if (target.pending) return notify("人像精修正在执行，请稍后再试")
  if (target.files.length && !confirm("替换精修页已有的照片？补充要求和参数会保留。")) return
  if (!addImages(target, [active.last.file])) return
  target.last = null
  switchTo(target)
}
$("#carry").onchange = $("#reverse-carry").onchange = event => { active.carry = event.target.checked }
$("#expand").onclick = $("#photo").onclick = () => showImage(outputURL)
$("#retry").onclick = submit
details.ontoggle = () => {
  if (details.open && active) {
    showDetails()
    details.scrollIntoView({ block: "nearest" })
  }
}
$("#history").onclick = () => { showHistory(); $("#records").showModal() }
$("#clear").onclick = () => { history.length = 0; showHistory() }
for (const dialog of all("dialog")) {
  dialog.querySelector(".close").onclick = () => dialog.close()
  dialog.onclick = event => { if (event.target === dialog) dialog.close() }
}
$("#lightbox").onclose = () => $("#lightbox img").removeAttribute("src")
document.addEventListener("keydown", event => {
  if ($("dialog[open]") || event.isComposing) return
  const shortcut = event.key === "Enter" && (event.ctrlKey || event.metaKey)
  if (!$("#editor").hidden && (event.key === "Escape" || shortcut)) {
    event.preventDefault()
    closeEditor()
    $("#toggle").focus()
  } else if (shortcut && !event.repeat) {
    event.preventDefault()
    submit()
  }
})
init().catch(() => {
  $("#health").className = "failed"
  $("#health span:last-child").textContent = "重新加载"
  notify("调试页面加载失败，请刷新重试")
})
