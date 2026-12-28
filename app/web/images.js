import { $, button, notify, shortcut, showImage } from "./ui.js"

const photos = $("#photos")
const picker = $("#picker")
const drop = $("#drag-tip")
let step, onChange
let dragIndex = null
let previews = []

export function addImages(target, files) {
  if (!target || target.pending || !files.length) return
  const next = target.limit === 1 ? [...files] : [...target.files, ...files]
  if (next.length > target.limit) {
    return notify(target.limit === 1 ? target.title + "一次只能使用一张图片" : "最多上传 8 张参考图，请先移除部分图片")
  }
  if (next.some(file => !["image/png", "image/jpeg", "image/webp"].includes(file.type))) {
    return notify("请选择 PNG、JPG 或 WebP 图片")
  }
  if (next.some(file => !file.size || file.size > 15000000)) return notify("每张图片须非空且不超过 15 MB")
  target.files = next
  return true
}

function addFiles(files) {
  if (addImages(step, files)) update()
}

function update() {
  renderImages(step, onChange)
  onChange()
}

function pick() {
  picker.value = ""
  picker.click()
}

function uploader() {
  const empty = step.files.length === 0
  const tile = button(empty ? "ImagePlus" : "Plus", "点击上传", pick)
  tile.className = "upload"
  const label = document.createElement("strong")
  label.textContent = empty ? "点击上传或拖入图片" : "点击上传"
  const tip = document.createElement("span")
  const key = document.createElement("kbd")
  key.textContent = shortcut + " V"
  if (empty) tip.append("也可以在页面直接粘贴 ", key)
  else tip.append("拖入或 ", key, " 粘贴")
  tile.append(label, tip)
  return tile
}

function reorder(start, end) {
  if (step.pending || start === end || start === null) return
  const [file] = step.files.splice(start, 1)
  step.files.splice(end, 0, file)
  update()
}

function thumbnail(file, index) {
  const single = step.limit === 1
  const url = URL.createObjectURL(file)
  previews.push(url)
  const tile = document.createElement("div")
  tile.className = "thumbnail"
  const view = button("ZoomIn", "查看 " + file.name, () => showImage(url))
  const image = new Image()
  image.src = url
  image.alt = file.name
  image.draggable = false
  view.replaceChildren(image)
  view.className = "view"
  image.onerror = () => notify("无法预览这张参考图，请替换文件")
  const remove = button("Trash2", "移除第 " + (index + 1) + " 张图", () => {
    step.files.splice(index, 1)
    update()
  })
  remove.className = "remove"
  tile.append(view, remove)
  if (single) {
    const replace = button("Replace", "替换参考图", pick)
    replace.append("替换")
    replace.className = "replace"
    tile.append(replace)
  } else {
    const number = document.createElement("span")
    number.textContent = index + 1
    number.className = "number"
    tile.append(number)
    tile.draggable = !step.pending
    tile.ondragstart = event => {
      dragIndex = index
      event.dataTransfer.effectAllowed = "move"
      event.dataTransfer.setData("text/plain", String(index + 1))
    }
    tile.ondragover = event => {
      if (dragIndex === null) return
      event.preventDefault()
      tile.classList.add("over")
    }
    tile.ondragleave = () => tile.classList.remove("over")
    tile.ondrop = event => {
      if (dragIndex === null) return
      event.preventDefault()
      reorder(dragIndex, index)
      tile.classList.remove("over")
      dragIndex = null
    }
    tile.ondragend = () => { dragIndex = null }
    const order = document.createElement("div")
    order.className = "order"
    if (index > 0) order.append(button("ArrowLeft", "向前移动", () => reorder(index, index - 1)))
    if (index < step.files.length - 1) order.append(button("ArrowRight", "向后移动", () => reorder(index, index + 1)))
    tile.append(order)
  }
  return tile
}

export function renderImages(current, changed) {
  step = current
  onChange = changed
  previews.forEach(url => URL.revokeObjectURL(url))
  previews = []
  const count = step.files.length
  picker.multiple = step.limit > 1
  photos.className = count === 0 ? "blank" : picker.multiple ? "multiple" : "single"
  photos.classList.toggle("compact", count >= 3)
  photos.replaceChildren(...step.files.map(thumbnail))
  if (count < step.limit) photos.append(uploader())
  $("#counter").textContent = count + " / " + step.limit
  $("#formats").textContent = count && !picker.multiple
    ? "拖拽、点击上传或 " + shortcut + " V 粘贴图片"
    : "PNG、JPG、WebP · 单张不超过 15 MB"
  const retouch = step.id === "retouch"
  $("#size").options[0].textContent = retouch ? "跟随原图比例" : count ? "跟随首图比例" : "默认 · 1024 × 1024"
  drop.textContent = retouch ? (count ? "松开以替换人像照片" : "松开以添加人像照片") : "松开以添加参考图"
}

picker.onchange = () => {
  addFiles(picker.files)
  picker.value = ""
}
$("#reuse").onclick = () => {
  const file = step.last?.file
  if (file) addFiles([file])
}
document.addEventListener("paste", event => {
  if ($("dialog[open]")) return
  const files = [...event.clipboardData.files].filter(file => file.type.startsWith("image/"))
  if (!files.length) return
  event.preventDefault()
  addFiles(files)
})
document.addEventListener("dragover", event => {
  if (!event.dataTransfer.types.includes("Files")) return
  event.preventDefault()
  if (!$("dialog[open]") && !step?.pending) drop.hidden = false
})
document.addEventListener("dragleave", event => {
  if (!event.relatedTarget) drop.hidden = true
})
document.addEventListener("drop", event => {
  if (!event.dataTransfer.files.length) return
  event.preventDefault()
  drop.hidden = true
  if (!$("dialog[open]")) addFiles(event.dataTransfer.files)
})
