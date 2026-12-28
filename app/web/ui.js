export const $ = selector => document.querySelector(selector)
export const all = selector => document.querySelectorAll(selector)
export const shortcut = /Mac|iPhone|iPad/.test(navigator.platform) ? "⌘" : "Ctrl"

export function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg")
  const use = document.createElementNS(svg.namespaceURI, "use")
  use.setAttribute("href", "/debug/assets/icons.svg#" + name)
  svg.append(use)
  svg.setAttribute("aria-hidden", "true")
  return svg
}

export function button(name, label, action) {
  const control = document.createElement("button")
  control.type = "button"
  control.title = label
  control.setAttribute("aria-label", label)
  control.append(icon(name))
  control.onclick = action
  return control
}

let toastTimer
export function notify(text) {
  clearTimeout(toastTimer)
  $("#toast").textContent = text
  $("#toast").hidden = false
  toastTimer = setTimeout(() => { $("#toast").hidden = true }, 3600)
}

// 局域网 HTTP 页面可能没有异步剪贴板权限。
export async function copy(text) {
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
  } catch {
    const temp = document.createElement("textarea")
    temp.value = text
    temp.style.position = "fixed"
    temp.style.opacity = "0"
    document.body.append(temp)
    temp.select()
    const copied = document.execCommand("copy")
    temp.remove()
    if (!copied) return notify("复制受限，请在文本框中手动复制")
  }
  notify("已复制")
}

export function showImage(url) {
  $("#lightbox img").src = url
  $("#lightbox").showModal()
}

export function readableSize(bytes) {
  return bytes >= 1000000 ? (bytes / 1000000).toFixed(1) + " MB" : Math.ceil(bytes / 1000) + " KB"
}
