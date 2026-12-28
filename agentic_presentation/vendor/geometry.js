/* Executed in a disposable, offline Chromium page. Return geometry, never markup.
   No user text is interpolated into HTML, SVG, script or selectors. */
async ({svg, template, items, palette}) => {
  const mount = document.querySelector('#mount')
  const frame = () => new Promise(resolve => requestAnimationFrame(resolve))
  const bounds = el => {
    const { x, y, width, height } = el.getBoundingClientRect()
    return [x, y, width, height]
  }
  const vector = el => {
    const matrix = el.getScreenCTM()
    const length = el.getTotalLength()
    return Array.from({length: 144}, (_, i) => {
      const pt = el.getPointAtLength(i * length / 144).matrixTransform(matrix)
      return [pt.x, pt.y]
    })
  }
  if (svg) {
    // Only the packaged, pinned Bricks assets are accepted by the caller.
    const root = new DOMParser().parseFromString(svg, 'image/svg+xml').documentElement
    root.style.display = 'block'
    mount.append(document.importNode(root, true))
    return [...mount.querySelectorAll('path[fill]')].map(p => ({
      color: p.getAttribute('fill'), points: vector(p), box: bounds(p)
    }))
  }
  const chart = new AntVInfographic.Infographic({
    container: mount, template, width:1120, height:460, padding:8, editable:false,
    themeConfig:{colorPrimary:palette[0], palette}
  })
  await chart.render({data:{items}})
  await frame()
  await frame()
  const root = mount.querySelector('svg')
  if (!root) throw new Error('Missing SVG')
  const all = selector => [...root.querySelectorAll(selector)].filter(e => !e.closest('defs'))
  const slots = all('foreignObject[data-indexes]').map(el => ({
    index: Number(el.dataset.indexes), role: el.dataset.elementType,
    box: bounds(el), text: el.textContent.trim()
  }))
  const steps = all('path[data-element-type="shape"]').map(el => ({
    box: bounds(el), stroke: Number(el.getAttribute('stroke-width')) * el.getScreenCTM().a
  }))
  const nodes = all('g[data-element-type="shapes-group"]').map(group =>
    [...group.querySelectorAll('path')].slice(0,2).map(vector))
  return { slots, steps, nodes,
    rects: all('rect[data-element-type="shape"]').map(bounds),
    arrows: all('polygon[data-element-type="shape"]').map(el =>
      [...el.points].map(p => {
        const pt = p.matrixTransform(el.getScreenCTM())
        return [pt.x,pt.y]
      })),
    tracks: all('path[stroke][fill="none"]').filter(p=>!p.dataset.elementType)
      .map(p=>p.getAttribute('d'))
  }
}
