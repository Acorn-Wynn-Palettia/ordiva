/** Hand-drawn orthographic sprites. Coordinates use a 96 × 48 ground diamond. */
import type { Sprite } from './model'
export type Ctx = CanvasRenderingContext2D
export const W = 48,
  H = 24
export const ink = '#254952'
export const tau = Math.PI * 2
export const noise = (x: number, y: number, k = 0) => {
  let n = Math.imul(x + 923, 374761393) + Math.imul(y + 409, 668265263) + k * 3991
  n = Math.imul(n ^ (n >>> 13), 1274126177)
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296
}

export function poly(c: Ctx, color: string, points: number[], border?: string, width = 1) {
  c.beginPath()
  c.moveTo(points[0], points[1])
  for (let i = 2; i < points.length; i += 2) c.lineTo(points[i], points[i + 1])
  c.closePath()
  if (color) {
    c.fillStyle = color
    c.fill()
  }
  if (border) {
    c.strokeStyle = border
    c.lineWidth = width
    c.stroke()
  }
}
export function line(c: Ctx, color: string, width: number, ...points: number[]) {
  c.beginPath()
  c.moveTo(points[0], points[1])
  for (let i = 2; i < points.length; i += 2) c.lineTo(points[i], points[i + 1])
  c.lineWidth = width
  c.strokeStyle = color
  c.stroke()
}
export function oval(
  c: Ctx,
  color: string,
  x: number,
  y: number,
  rx: number,
  ry = rx,
  stroke?: string,
  width = 1
) {
  c.beginPath()
  c.ellipse(x, y, rx, ry, 0, 0, tau)
  if (color) {
    c.fillStyle = color
    c.fill()
  }
  if (stroke) {
    c.strokeStyle = stroke
    c.lineWidth = width
    c.stroke()
  }
}
export function box(
  c: Ctx,
  col: string,
  x: number,
  y: number,
  w: number,
  h: number,
  r = 0,
  stroke?: string,
  width = 1
) {
  c.fillStyle = col
  c.beginPath()
  c.roundRect(x, y, w, h, r)
  c.fill()
  if (stroke) {
    c.strokeStyle = stroke
    c.lineWidth = width
    c.stroke()
  }
}
export function gradient(c: Ctx, y: number, y2: number, ...colors: string[]) {
  const g = c.createLinearGradient(0, y, 0, y2)
  colors.forEach((col, i) => g.addColorStop(i / (colors.length - 1), col))
  return g
}
export function diamond(c: Ctx, color: string, w = W, h = H, y = 0, border?: string, width = 1) {
  poly(c, color, [0, -h + y, w, y, 0, h + y, -w, y], border, width)
}

function block(
  c: Ctx,
  x: number,
  y: number,
  w: number,
  h: number,
  top: string,
  left: string,
  right: string,
  stroke = ink
) {
  const d = w / 2
  poly(c, left, [x - w, y - h, x, y + d - h, x, y + d, x - w, y], stroke, 1.45)
  poly(c, right, [x, y + d - h, x + w, y - h, x + w, y, x, y + d], stroke, 1.45)
  poly(c, top, [x, y - d - h, x + w, y - h, x, y + d - h, x - w, y - h], stroke, 1.45)
  line(c, '#ffffff8a', 1, x - w + 2, y - h, x, y + d - h - 1, x + w - 2, y - h)
}
function drum(
  c: Ctx,
  x: number,
  y: number,
  w: number,
  h: number,
  top: string,
  l: string,
  r: string,
  stroke = ink
) {
  const d = w * 0.43
  c.beginPath()
  c.moveTo(x - w, y - h)
  c.ellipse(x, y, w, d, 0, Math.PI, 0, true)
  c.lineTo(x + w, y - h)
  c.closePath()
  const g = c.createLinearGradient(x - w, y, x + w, y)
  g.addColorStop(0, l)
  g.addColorStop(0.36, l)
  g.addColorStop(0.58, r)
  g.addColorStop(1, r)
  c.fillStyle = g
  c.fill()
  c.lineWidth = 1.65
  c.strokeStyle = stroke
  c.stroke()
  oval(c, top, x, y - h, w, d, stroke, 1.65)
}
function glass(c: Ctx, x: number, y: number, w: number, h: number) {
  box(c, '#103448', x, y, w, h, h / 2, '#142e39', 1.5)
  box(c, '#266477', x + 2, y + 1, w - 4, h * 0.33, h * 0.16)
  line(c, '#9efcf6', 1.6, x + 3, y + h - 2, x + w - 4, y + h - 2)
}
function pine(c: Ctx, x: number, y: number, size: number, tint = 0) {
  c.save()
  c.translate(x, y)
  c.scale(size, size)
  const colors = [
    ['#224f44', '#246452', '#338562', '#54a85f', '#86c75c', '#b5dc68'],
    ['#204e48', '#21655a', '#2b8768', '#43a576', '#68bf75', '#b0db78'],
    ['#234a46', '#24584a', '#347554', '#4f9950', '#75b14c', '#bad35b'],
  ][tint % 3]
  box(c, '#794833', -4, -20, 9, 21, 2, '#494f3a', 1.2)
  box(c, '#d5904b', -3, -12, 3, 12, 1)
  for (let i = 0; i < 3; i++) {
    const p = -13 - i * 14,
      r = 25 - 5 * i,
      tip = p - (i === 2 ? 30 : 35)
    const out = [
      -r,
      p - 3,
      -r * 0.63,
      p - 13,
      0,
      tip,
      r * 0.65,
      p - 13,
      r,
      p - 1,
      r * 0.43,
      p + 5,
      -r * 0.19,
      p + 8,
      -r * 0.7,
      p + 4,
    ]
    poly(c, colors[1], out, colors[0], 1.8)
    poly(c, colors[2], [0, tip, r, p - 1, r * 0.43, p + 5, r * 0.08, p + 3])
    poly(c, colors[3], [
      -r,
      p - 3,
      0,
      tip,
      r * 0.2,
      p - 11,
      r * 0.05,
      p + 3,
      -r * 0.19,
      p + 7,
      -r * 0.7,
      p + 3,
    ])
    poly(c, colors[4], [0, tip, -r * 0.18, p - 9, -r * 0.7, p + 2, -r, p - 3])
    poly(c, colors[5], [0, tip, -r * 0.47, p - 11, -r * 0.87, p - 4])
    if (i < 2) poly(c, '#073d3d55', [-r * 0.62, p - 16, 0, p - 6, r * 0.61, p - 14, 0, p - 29])
  }
  c.restore()
}
function stone(c: Ctx, x: number, y: number, s: number) {
  c.save()
  c.translate(x, y)
  c.scale(s, s)
  poly(c, '#778587', [-19, -3, -15, -14, -4, -21, 9, -20, 17, -14, 21, -2, 8, 5, -8, 5], '#526968', 1.3)
  poly(c, '#c7cec2', [-15, -14, -4, -21, 9, -20, 17, -14, 3, -8, -7, -8])
  poly(c, '#a1b4ad', [-19, -3, -15, -14, -7, -8, -9, 4])
  poly(c, '#64797e', [17, -14, 21, -2, 8, 5, 3, -8])
  poly(c, '#e3dfca', [-15, -14, -4, -21, 9, -20, -2, -18])
  c.restore()
}
function shard(c: Ctx, x: number, y: number, s: number, r: number, blue = false) {
  c.save()
  c.translate(x, y)
  c.rotate(r)
  c.scale(s, s)
  const [outline, dark, mid, light, white] = blue
    ? ['#126c81', '#159baa', '#30ded6', '#8cfaff', '#e1fff2']
    : ['#9e6417', '#ef8618', '#ffbd19', '#ffe65e', '#fff9bb']
  poly(c, mid, [-12, -7, -12, -29, -2, -44, 9, -36, 13, -27, 10, -6, 0, 1], outline, 1.8)
  poly(c, dark, [6, -24, 13, -27, 10, -6, 0, 0])
  poly(c, light, [-11, -6, -12, -29, -4, -25, 0, 0])
  poly(c, white, [-2, -43, -12, -29, -4, -25, 6, -24])
  poly(c, light, [-2, -43, 9, -35, 12, -27, 6, -24])
  line(c, '#fffde6', 1.4, -11, -28, -3, -25, 6, -24, 10, -26)
  c.restore()
}
function flag(c: Ctx, x: number, y: number, s = 1) {
  c.save()
  c.translate(x, y)
  c.scale(s, s)
  line(c, ink, 3.6, 0, 0, 0, -38)
  line(c, '#fff1bd', 1.2, -1, 0, -1, -38)
  oval(c, '#ffca55', 0, -39, 2.4, 2.4, ink)
  poly(c, '#ee6434', [1, -36, 13, -36, 24, -32, 19, -26, 24, -22, 12, -24, 1, -22], '#993f25', 1)
  poly(c, '#ff9754', [1, -35, 13, -35, 14, -25, 1, -23])
  poly(c, '#fff5ce', [7, -33, 11, -30, 7, -26, 4, -30])
  c.restore()
}
function core(c: Ctx) {
  // White ceramic observatory with a navy docking ring and solar wings.
  drum(c, 0, 0, 42, 7, '#769191', '#6a8388', '#3c5c66')
  drum(c, 0, -6, 39, 7, '#d7e6d8', '#e8ead7', '#829da1')
  for (const side of [-1, 1]) {
    c.save()
    c.scale(side, 1)
    block(c, 32, -13, 14, 12, '#f4f4dc', '#b5c7c0', '#799698')
    poly(c, '#297689', [21, -25, 32, -30.5, 43, -25, 32, -19.5], ink, 1.2)
    line(c, '#78dccb', 1, 26, -22, 37, -28)
    line(c, '#78dccb', 1, 27, -28, 38, -22)
    box(c, '#f09d36', 31, -16, 5, 4, 1)
    c.restore()
  }
  drum(c, 0, -10, 29, 24, '#fffce9', '#f9f4de', '#bcd0c9')
  drum(c, 0, -20, 30, 9, '#309693', '#147674', '#135960')
  drum(c, 0, -29, 31, 7, '#fdfff1', '#fffbe5', '#95b5b7')
  oval(c, '#537b7b', 0, -36, 23, 9, ink, 1.5)
  drum(c, 0, -36, 18, 5, '#a5ddc8', '#73b8b0', '#44767b')
  c.fillStyle = gradient(c, -60, -38, '#e2fff6', '#70eadc', '#209ca7')
  c.beginPath()
  c.arc(0, -42, 15, Math.PI, 0)
  c.ellipse(0, -42, 15, 6, 0, 0, Math.PI)
  c.fill()
  c.strokeStyle = ink
  c.lineWidth = 1.8
  c.stroke()
  oval(c, '#f1fffa', -5, -51, 5, 2.7)
  line(c, '#9af8e6', 2, -11, -42, -6, -40, 5, -40)
  box(c, '#416772', -10, -17, 20, 19, 4, ink, 2)
  box(c, '#1b414c', -7, -14, 14, 16, 2)
  box(c, '#faca44', -5, -13, 10, 3, 1)
  poly(c, '#92a7a3', [-7, 0, 7, 0, 13, 10, -13, 10], ink, 1)
  for (let i = 0; i < 3; i++) line(c, '#e1e2bd', 1.6, -8 - i, 2 + 3 * i, 8 + i, 2 + 3 * i)
  for (const sign of [-1, 1]) {
    line(c, '#84ffff', 2, sign * 15, -16, sign * 22, -18)
    oval(c, '#ffb149', sign * 21, -9, 3, 2, ink)
  }
  flag(c, 21, -37, 1)
  line(c, ink, 2, -24, -39, -24, -55)
  oval(c, '#ff7140', -24, -55, 3, 3, ink)
}
function bot(c: Ctx, kind: Sprite) {
  const soldier = kind === 'guard',
    harrier = kind === 'harrier',
    enemy = kind === 'raider' || harrier,
    log = kind === 'logger'
  const shell = harrier
    ? '#993ca6'
    : enemy
      ? '#e75e4d'
      : soldier
        ? '#4ca9c4'
        : log
          ? '#70b956'
          : '#ffb528'
  const light = harrier
    ? '#f79aef'
    : enemy
      ? '#ff9c66'
      : soldier
        ? '#8ed9e3'
        : log
          ? '#c4e678'
          : '#ffdd67'
  const trim = enemy ? '#783b49' : '#e7ebdc'
  c.save()
  if (harrier) {
    for (const sign of [-1, 1]) {
      c.save()
      c.scale(sign, 1)
      poly(c, '#744581', [9, -23, 31, -34, 25, -12, 15, -4], ink, 2)
      line(c, '#ffd56a', 3, 25, -26, 21, -16, 16, -12)
      c.restore()
    }
  } else if (enemy) {
    for (const sign of [-1, 1]) {
      for (const y of [-10, -1]) {
        line(c, '#472e41', 5, sign * 8, y - 5, sign * 18, y - 10, sign * 23, y + 2)
        oval(c, '#e3554c', sign * 18, y - 10, 3.5, 3, ink)
      }
    }
  } else {
    for (const sign of [-1, 1]) {
      box(c, '#26424b', sign * 10 - 6, -13, 12, 18, 5, '#173541', 2)
      box(c, '#58717a', sign * 10 - 4, -10, 8, 9, 3)
      line(c, '#1c404a', 2, sign * 10 - 4, -4, sign * 10 + 4, -4)
    }
  }
  box(c, shell, -13, -20, 26, 19, 6, ink, 2)
  box(c, trim, -10, -12, 20, 10, 3, ink, 1.4)
  box(c, shell, -5, -10, 10, 5, 1)
  for (const sign of [-1, 1]) {
    box(c, trim, sign * 16 - 4, -18, 8, 12, 3, ink, 1.6)
    box(c, '#294651', sign * 16 - 3, -10, 6, 5, 2)
  }
  if (enemy) {
    poly(c, '#744252', [-16, -22, -21, -40, -8, -32, 13, -31, 21, -40, 16, -21], ink, 2)
  } else {
    line(c, ink, 2.4, 7, -29, 10, -41)
    oval(c, soldier ? '#85ffef' : '#ff7430', 10, -41, 3, 3, ink, 1.4)
  }
  box(c, shell, -17, -33, 34, 23, 9, ink, 2)
  box(c, light, -14, -32, 27, 7, 4)
  box(c, '#ffffffaf', -11, -31, 12, 2.5, 1)
  glass(c, -13, -26, 26, 13)
  for (const x of [-6, 5]) {
    if (enemy) line(c, '#ff9668', 3.2, x - 2, -20 - Math.sign(x) * -2, x + 2, -20 - Math.sign(x) * 2)
    else box(c, '#81ffea', x - 1, -23, 3.6, 6, 1.7)
  }
  if (soldier) {
    box(c, '#386775', 10, -22, 11, 20, 4, ink, 2)
    oval(c, '#d2fffd', 15, -3, 4.5, 3, ink, 2)
  }
  c.restore()
}
function building(c: Ctx, kind: Sprite) {
  if (kind === 'wall') {
    block(c, 0, -1, 36, 8, '#b6b9a8', '#859b95', '#526b72')
    for (let i = 0; i < 3; i++) block(c, 0, -9 - i * 9, 33, 9, '#dedfcf', '#b0c2bc', '#758d92')
    for (const s of [-1, 1]) {
      line(c, ink, 2, 22 * s, -22, 22 * s, -13)
      line(c, ink, 2, 12 * s, -8, 12 * s, 1)
      line(c, '#ffca47', 4, 6 * s, -20, 28 * s, -31)
    }
    return
  }
  block(c, 0, -1, 36, 8, '#9db3ab', '#94a9a6', '#5a7980')
  if (kind === 'tower') {
    drum(c, 0, -8, 24, 11, '#456570', '#486671', '#2a4858')
    drum(c, 0, -14, 20, 18, '#ddeddb', '#f9f3d7', '#95b1af')
    drum(c, 0, -23, 21, 5, '#ffaa29', '#ffb932', '#d78325')
    drum(c, 0, -31, 23, 9, '#5a8789', '#287477', '#265961')
    box(c, '#f5f4d7', -18, -57, 34, 23, 10, ink, 2)
    glass(c, -12, -51, 20, 8)
    poly(c, '#63818d', [8, -52, 32, -42, 32, -32, 22, -29, 2, -41], ink, 2)
    poly(c, '#87a0a9', [8, -52, 32, -42, 23, -39, 4, -48])
    oval(c, '#3e6775', 28, -36, 7, 8, ink, 2)
    oval(c, '#70f2eb', 28, -36, 4, 5)
    line(c, ink, 2, -12, -56, -12, -66)
    oval(c, '#fd8b32', -12, -66, 3, 3, ink)
  } else if (kind === 'barracks') {
    block(c, 0, -7, 32, 24, '#8cc7cc', '#b8d2d5', '#5995a1')
    block(c, 0, -31, 34, 7, '#529fb7', '#37849d', '#285670')
    poly(c, '#193d51', [-26, -19, -6, -9, -6, 7, -26, -3], ink, 1.5)
    for (let n = 0; n < 3; n++) line(c, '#93cace', 2, -24, -16 + n * 4, -8, -8 + n * 4)
    for (const y of [-21, -14]) line(c, '#f5e8b5', 3, 7, y + 5, 14, y - 1, 21, y - 3)
    flag(c, -10, -39, 0.74)
  } else if (kind === 'forge') {
    block(c, 0, -9, 32, 21, '#fbc45b', '#d4c3a4', '#8b8175')
    block(c, 0, -28, 35, 5, '#ffa945', '#ea8735', '#ad5427')
    for (const [x, y, h] of [
      [-14, -33, 15],
      [8, -38, 22],
    ]) {
      drum(c, x, y, 9, h, '#354953', '#98a8a8', '#57696e')
      drum(c, x, y - h + 5, 10, 5, '#66402c', '#f5b850', '#db733b')
      oval(c, '#ff8139', x, y - h, 6, 2)
    }
    box(c, '#5b4540', -20, -21, 18, 16, 4, ink, 1.4)
    box(c, '#fd762d', -17, -18, 12, 11, 3)
    box(c, '#ffe46a', -15, -13, 8, 5, 1)
    for (let i = 0; i < 3; i++) line(c, ink, 2.2, 7, -10 - i * 4, 24, -18 - i * 4)
  } else {
    drum(c, 0, -7, 30, 7, '#fff9e6', '#d3ddca', '#839fa3')
    drum(c, 0, -14, 23, 9, '#1b696c', '#1b8379', '#1c6264')
    drum(c, 0, -22, 20, 10, '#fffbdd', '#ffc653', '#e6922d')
    oval(c, '#22565b', 0, -33, 15, 6)
    shard(c, 0, -38, 1.05, 0, true)
    for (const x of [-20, 20]) {
      poly(c, '#f6f3d9', [x - 5, -21, x - 4, -50, x, -58, x + 5, -51, x + 6, -21], ink, 1.8)
      box(c, '#ffbe49', x - 4, -39, 9, 7, 2)
    }
  }
}
export function sprite(c: Ctx, kind: Sprite, variant = 0, stock = 100) {
  c.save()
  c.lineCap = c.lineJoin = 'round'
  switch (kind) {
    case 'core':
      core(c)
      break
    case 'tree': {
      const size = stock === 0 ? 0.45 : 0.79 + (variant % 5) * 0.055
      if (variant % 3 === 1) pine(c, -16, -4, size * 0.68, variant + 1)
      pine(c, variant % 3 === 1 ? 6 : -3, 1, size, variant)
      if (variant % 4 === 0) pine(c, 17, 7, size * 0.54, variant + 1)
      break
    }
    case 'crystal':
      stone(c, 1, -1, 0.95)
      shard(c, -10, 0, 0.64, -0.57)
      shard(c, 0, 1, stock >= 64 ? 1.08 : 0.59, 0.12)
      shard(c, 11, 6, 0.71, 0.52)
      shard(c, -7, 9, 0.52, -0.31)
      stone(c, 17, 9, 0.31)
      break
    case 'rock':
      stone(c, -9, -3, 1.12)
      stone(c, 10, 5, 0.8)
      stone(c, -14, 7, 0.41)
      break
    case 'colonist':
    case 'freighter': {
      const colony = kind === 'colonist'
      const trim = colony ? '#36ac92' : '#7864aa'
      for (const x of [-18, 18]) {
        drum(c, x, 0, 9, 10, '#9bd2d1', '#579dad', '#274454')
        line(c, '#89fff7', 2, x - 4, -1, x + 4, -1)
      }
      block(c, 0, -4, 25, 10, '#e8f0df', trim, '#3e6b77')
      if (colony) {
        drum(c, 0, -14, 16, 14, '#fff7cc', '#f3bb64', '#cf8347')
        drum(c, 0, -27, 12, 6, '#97eac8', trim, '#177367')
        glass(c, -9, -23, 18, 8)
        flag(c, 5, -33, 0.55)
      } else {
        for (const x of [-10, 10]) {
          block(c, x, -13, 10, 15, '#d7baf0', trim, '#52477e')
          line(c, '#ffdd77', 2, x - 6, -25, x - 6, -12)
        }
        glass(c, -8, -14, 16, 7)
      }
      break
    }
    case 'worker':
    case 'logger':
    case 'guard':
    case 'raider':
    case 'harrier':
      bot(c, kind)
      break
    case 'tower':
    case 'wall':
    case 'forge':
    case 'barracks':
    case 'beacon':
      building(c, kind)
      break
    case 'site':
      flag(c, 0, 0, 1.1)
      break
    case 'credit':
      drum(c, 0, 0, 16, 7, '#ffe873', '#ffbe31', '#e78220', '#9b561b')
      oval(c, '#ffb522', 0, -7, 11, 4.5, '#ef8f1c', 1)
      poly(c, '#fff497', [0, -11, 7, -7, 0, -3, -7, -7])
      break
    case 'wood':
      for (const [x, y] of [
        [-6, 1],
        [5, 5],
        [0, -6],
      ]) {
        poly(c, '#995322', [x - 14, y - 4, x + 7, y - 14, x + 13, y - 4, x - 8, y + 6], '#714128', 1.5)
        oval(c, '#ffce80', x - 10, y, 6, 6, '#784229', 1.5)
        oval(c, '#c87337', x - 10, y, 3, 3)
        line(c, '#efaa54', 2, x - 6, y - 6, x + 7, y - 12)
      }
      break
    case 'alloy':
      block(c, -5, 0, 13, 7, '#e6fae6', '#9ac7ca', '#5c8596')
      block(c, 5, -6, 13, 7, '#f5ffff', '#a8c9d4', '#68889a')
      break
    case 'token':
      shard(c, 0, 6, 0.71, 0.1, true)
      break
    case 'chip':
      for (let i = -9; i <= 10; i += 6) {
        line(c, '#b38735', 3.5, i, -19, i, 9)
        line(c, '#b38735', 3.5, -15, i - 5, 15, i - 5)
      }
      box(c, '#996de1', -12, -17, 24, 24, 5, '#513e81', 1.7)
      box(c, '#d6baff', -7, -12, 14, 14, 3, '#7455bb', 1.7)
      break
  }
  c.restore()
}
