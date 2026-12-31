.pragma library

// A loose page should keep falling after the much heavier folder has gone.
// Distances below are logical pixels before the shell's UI scale.
const paths = {
    folder: "file", text: "paper", markdown: "paper", pdf: "paper", book: "file", sheet: "file",
    slides: "flip", archive: "hop", image: "snapshot", paint: "drop", vector: "arc",
    audio: "music", video: "flip", subtitles: "bubble", code: "type", config: "wheel",
    data: "stack", font: "type", model: "hop", print: "coil", link: "arc", mail: "plane",
    app: "flip", package: "hop", disk: "wheel", game: "bubble", torrent: "rain",
    calendar: "paper", key: "wheel", map: "paper", file: "paper",
    folderMusic: "music", folderDownloads: "rain", folderPictures: "snapshot",
    blender: "hop", voxel: "tumble"
}
const details = {
    page: "paper", curl: "paper", spread: "paper", ribbon: "paper", stamp: "paper",
    pie: "wheel", bars: "stack", zipper: "rain", sun: "bubble", play: "arc",
    nodes: "arc", tile: "stack", heart: "bubble", potion: "hop", pin: "rain",
    heading: "glyph", emphasis: "bubble", taskDone: "bubble",
    flower: "music", check: "bubble", lock: "hop", tag: "leap", filament: "coil",
    note: "music", eighth: "music", down: "rain", image: "snapshot", cat: "leap",
    wire: "hop", facet: "tumble", soil: "tumble", chip: "tumble", leaf: "leaf",
    pixel: "pixel", drop: "drop", brackets: "glyph", syntax: "glyph", semi: "glyph",
    bold: "glyph", serif: "glyph", script: "glyph", type: "glyph"
}
const life = {
    paper: 1.94, file: 1.34, music: 1.48, hop: 1.16, snapshot: 1.24, drop: 0.94,
    arc: 0.93, flip: 1.06, bubble: 1.22, type: 0.99, wheel: 1.15, stack: 0.94,
    coil: 1.26, plane: 1.42, rain: 1.01, leap: 1.48, tumble: 1.08, leaf: 1.86,
    pixel: 0.83, glyph: 1.21
}

// A fragment owns one set of parameters, reused on its next flight. Its
// position is a function of age, not the number of frames rendered so far.
function launch(f, kind, sprite, x, y, angle, unit, burst, vx = 0, vy = 0) {
    const dx = Math.cos(angle), dy = Math.sin(angle)
    f.path = details[sprite] || paths[kind]
    f.time = 0
    f.life = life[f.path] * (0.87 + Math.random() * 0.26)
    f.unit = unit
    f.x = x + dx * 22 * unit
    f.y = y + dy * 22 * unit
    f.side = dx < 0 ? -1 : 1
    f.phase = Math.random() * 6.283185
    const impulse = (burst ? 43 : 24) + Math.random() * 26
    // Capture 60 ms of hand motion once. Limit the vector, not each axis,
    // so even a fast diagonal flick carries fragments in the right direction.
    const carry = Math.min(0.06 / unit, 52 / Math.hypot(vx, vy))
    f.vx = dx * impulse + vx * carry
    f.vy = dy * impulse * 0.76 - 21 + vy * carry
    f.hit = f.path === "paper" || f.path === "leaf" || f.path === "drop" ? -1 : 1
    f.tilt = (Math.random() - 0.5) * 32
    f.size = (sprite === kind ? 1.06 : 1.14) * (0.9 + Math.random() * 0.36) * unit
}

// For paper, leaves and paint, y(t) = rise*t + gravity*t². Find first
// contact once, even if a slow frame skips the entire top of the parabola.
function contact(f, x, y, xmin, ymin, xmax, ymax) {
    const paint = f.path === "drop"
    const rise = 2 * f.vy - (paint ? 69 : 16)
    const gravity = (paint ? 169 : 145) - f.vy
    f.rise = rise
    f.gravity = gravity
    const top = rise * rise - 4 * gravity * (y - ymin) / f.unit
    const ceiling = paint && rise < 0 && top >= 0
    const fall = rise * rise + 4 * gravity * (ymax - y) / f.unit
    const ty = (-rise + (ceiling ? -Math.sqrt(top) : Math.sqrt(fall))) / (2 * gravity)
    f.hit = Math.min(1, ty)
    if (!paint)
        return

    // Horizontal travel is vx*t*(2.6-t). Use the inward normal of the
    // earliest surface, bisecting the normals at a corner.
    const gap = f.vx < 0 ? xmin - x : xmax - x
    const tx = f.vx && gap / f.unit / f.vx <= 1.6
        ? 1.3 - Math.sqrt(1.69 - gap / f.unit / f.vx) : Infinity
    f.hit = Math.min(f.hit, tx)
    const corner = Math.abs(tx - ty) < 0.01
    const side = f.vx < 0 ? 1 : -1
    f.normal = corner ? side * (ceiling ? 135 : 45)
        : tx < ty ? side * 90 : ceiling ? 180 : 0
}

// Reflect the excess distance, not the entire displacement. Fold any
// additional crossings on tiny previews without iterating over impacts.
function bounce(value, lo, hi) {
    if (value >= lo && value <= hi)
        return value
    const span = hi - lo
    if (!span)
        return lo
    const excess = (value < lo ? lo - value : value - hi) * 0.68 % (2 * span)
    const inward = span - Math.abs(span - excess)
    return value < lo ? lo + inward : hi - inward
}

function advance(f, bit, dt, width = Infinity, height = Infinity) {
    f.time += dt
    if (f.time >= f.life)
        return false
    const xmin = width === Infinity ? -Infinity : Math.min(width / 2, 8 * f.unit)
    const ymin = height === Infinity ? -Infinity : Math.min(height / 2, 8 * f.unit)
    const xmax = width - xmin, ymax = height - ymin
    const x0 = Math.max(xmin, Math.min(xmax, f.x))
    const y0 = Math.max(ymin, Math.min(ymax, f.y))
    if (f.hit < 0)
        contact(f, x0, y0, xmin, ymin, xmax, ymax)

    const age = f.time / f.life
    const t = Math.min(age, f.hit)
    const left = 1 - age
    const push = 1 - (1 - t) * (1 - t) * (1 - t)
    let x = f.vx * push, y = f.vy * push
    let tilt = f.tilt, fold = 1, size = 1, opacity = Math.min(1, left * 4.5)
    switch (f.path) {
    case "leaf":
    case "paper": {
        const leaf = f.path === "leaf"
        const a = f.phase + (leaf ? 16 : 9) * t
        x += (leaf ? 15 : 22) * Math.sin(a) * push
        y = t * (f.rise + f.gravity * t)
        tilt += (leaf ? 65 : 29) * Math.cos(a)
        fold = 0.79 + 0.21 * Math.sin(2 * a)
        if (age >= f.hit) {
            const settled = Math.min(1, (age - f.hit) * f.life * 7)
            tilt *= 1 - settled
            fold += (0.32 - fold) * settled
        }
        break
    }
    case "file":
        y += 106 * t * t
        tilt += f.side * 32 * t
        break
    case "music":
        x += 13 * Math.sin(t * 11 + f.phase) * push
        y -= 92 * t
        tilt += 18 * Math.sin(t * 11 + f.phase)
        break
    case "hop": {
        // A small second arc after landing, not a second emission.
        const fall = Math.min(1, t / 0.71)
        y += 109 * fall * fall - 49 * fall
        if (t > 0.71)
            y -= 19 * Math.sin((t - 0.71) * Math.PI / 0.29)
        tilt += f.side * 115 * t
        break
    }
    case "leap": {
        const leap = Math.abs(Math.sin(t * Math.PI * 2))
        x += f.side * 43 * t
        y += 61 * t * t - 40 * leap * (1 - t * 0.5)
        tilt = f.side * 12 * Math.sin(t * Math.PI * 4)
        fold = 0.8 + 0.25 * leap
        break
    }
    case "tumble":
        x += f.side * 24 * t
        y += 144 * t * t - 43 * t
        tilt += f.side * 274 * t
        fold = 0.75 + 0.25 * Math.cos(t * 15)
        break
    case "pixel":
        x += f.side * 35 * t
        y += 88 * t * t - 37 * t
        tilt = 0
        size = 1.14 - 0.64 * t
        break
    case "glyph":
        y += 105 * t * t
        tilt *= left
        break
    case "snapshot":
        y += 55 * t * t - 13 * t
        tilt += f.side * 24 * push
        size += 0.2 * Math.sin(Math.min(1, t * 4) * Math.PI)
        break
    case "drop":
        x = f.vx * t * (2.6 - t)
        y = t * (f.rise + f.gravity * t)
        if (age >= f.hit) {
            const spread = (age - f.hit) * f.life / 0.28
            if (spread >= 1)
                return false
            if (bit.sprite !== "splash") {
                bit.sprite = "splash"
                bit.icon = ""
                bit.pattern = null
            }
            tilt = f.normal
            size = (1 + 1.8 * Math.min(0.3, spread)) * (1 - 0.78 * spread)
            fold = 1 - 0.7 * spread
            opacity *= 1 - spread
        } else {
            fold = 0.76 + 0.6 * Math.abs(2 * t - 1)
        }
        break
    case "arc":
        x += f.side * 54 * t
        y -= 38 * Math.sin(t * Math.PI)
        tilt += (t - 0.5) * f.side * 72
        break
    case "flip":
        y += 68 * t * t
        tilt += f.side * 35 * t
        fold = 0.15 + 0.85 * Math.abs(Math.cos(t * Math.PI * 2))
        break
    case "bubble":
        y -= t * 77
        tilt *= left
        size += 0.12 * Math.sin(t * 13)
        break
    case "type":
        x += f.side * 23 * t
        y -= 41 * t
        tilt = 0
        break
    case "wheel":
        y += 92 * t * t
        tilt += f.side * 235 * push
        break
    case "stack":
        x *= 0.64
        y -= 64 * t
        tilt *= left * left
        break
    case "coil":
        x += 17 * Math.sin(f.phase + t * 15) * push
        y += t * 76
        tilt += f.side * 105 * t
        break
    case "plane":
        x += f.side * 70 * t
        y -= 36 * t + 16 * Math.sin(6 * t)
        tilt -= 17 * f.side * Math.cos(6 * t)
        break
    case "rain":
        x *= 0.74
        y += 130 * t * t
        tilt *= left
        break
    }
    x = x0 + x * f.unit
    y = y0 + y * f.unit
    const solid = f.path === "hop" || f.path === "tumble"
    bit.x = (solid ? bounce(x, xmin, xmax) : Math.max(xmin, Math.min(xmax, x))) - 8
    bit.y = (solid ? bounce(y, ymin, ymax) : Math.max(ymin, Math.min(ymax, y))) - 8
    bit.rotation = tilt
    bit.fold = fold
    bit.opacity = opacity
    bit.scale = f.size * size * Math.min(1, 0.63 + f.time * 6, 0.52 + left * 2)
    return true
}
