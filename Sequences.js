.pragma library

// Bounds include the detached pieces. Fit the whole action at pickup, not
// individual sprites as they move: a clamped film frame would break the strip.
const scenes = {
    markdown: { count: 6, radius: 34, top: 37, bottom: 28, life: 1.58 },
    archive: { count: 11, radius: 46, top: 36, bottom: 69, life: 0.94 },
    video:   { count: 4, radius: 50, top: 26, bottom: 41, life: 1.36 },
    audio:   { count: 5, radius: 44, top: 84, bottom: 16, life: 1.34 },
    print:   { count: 9, radius: 32, top: 46, bottom: 18, life: 1.74 },
    image:   { count: 12, radius: 44, top: 33, bottom: 46, life: 1.06 },
    torrent: { count: 11, radius: 46, top: 46, bottom: 46, life: 1.36 }
}
const files = ["page", "file", "text", "page"]
const layers = [20, 26, 32, 30, 22, 14, 12, 19]
const arrow = [0,-2, 0,-1, 0,0, -1,0, 1,0, -2,0, 2,0, -1,1, 0,1, 1,1, 0,2]

function count(kind) {
    return scenes[kind]?.count || 0
}

function begin(f, kind, index, cx, cy, unit, width, height) {
    const scene = scenes[kind]
    const w = 2 * scene.radius, h = scene.top + scene.bottom
    const gap = 28 * unit
    const side = (Math.max(cx, width - cx) - gap) / w
    const vertical = (Math.max(cy, height - cy) - gap) / h
    const fit = Math.min(unit, width / w, height / h)
    const size = Math.min(fit, Math.max(side, vertical, 0.1 * fit))
    let x = cx, y = cy
    if (side >= size && (kind !== "video" || vertical < size))
        x += (cx < width / 2 ? 1 : -1) * (gap + scene.radius * size)
    else
        y += cy < height / 2 ? gap + scene.top * size : -gap - scene.bottom * size
    f.x = Math.min(width - scene.radius * size, Math.max(scene.radius * size, x)) - 8
    f.y = Math.min(height - scene.bottom * size, Math.max(scene.top * size, y)) - 8
    f.unit = size
    f.kind = kind
    f.index = index
    f.time = 0
    f.life = scene.life
    if (kind === "archive" && index >= 7)
        f.life = 1.24 + (index - 7) * 0.10
    else if (kind === "audio")
        f.life += index * 0.055
    else if (kind === "print" && index === layers.length)
        f.life = 1.36
    else if (kind === "torrent") {
        f.vx = 38 * Math.cos(index * 2.4)
        f.vy = 38 * Math.sin(index * 2.4)
    }
}

function ease(t) {
    t = Math.max(0, Math.min(1, t))
    return t * t * (3 - 2 * t)
}

function advance(f, bit, dt) {
    f.time += dt
    const t = f.time, i = f.index
    if (t >= f.life) {
        bit.opacity = 0
        return false
    }
    let sprite, x = 0, y = 0, scale = 1, fold = 1, rotation = 0
    let opacity = Math.min(1, (f.life - t) * 5)
    switch (f.kind) {
    case "markdown": {
        // Write the heading and two tasks from a fixed left margin. Check
        // each box only after its line is complete, even on a delayed frame.
        const row = Math.floor(i / 2)
        const age = t - row * 0.18
        const rise = ease((t - 1.12) / 0.46)
        y = (row - 1) * 16 - 10 * rise
        if (i % 2) {
            const ink = ease((age - 0.06) / 0.28)
            const length = (row === 0 ? 32 : row === 1 ? 25 : 19) * ink
            sprite = row ? "mdLine" : "mdTitle"
            x = -7 + length / 2
            scale = Math.max(0.01, length / 12)
            fold = 1 / scale
            opacity *= ink
        } else {
            const tick = age - 0.42 - row * 0.1
            const enter = ease(age / 0.15)
            sprite = !row ? "heading" : tick < 0 ? "taskBox" : "taskDone"
            x = -19
            scale = 0.65 + 0.35 * enter
            if (row && tick >= 0 && tick < 0.2)
                scale += 0.28 * Math.sin(tick * Math.PI / 0.2)
            if (row)
                opacity *= enter
        }
        break
    }
    case "archive": {
        const pull = 48 * ease((t - 0.06) / 0.58) - 24
        if (i < 6) {
            // Hinges open in the wake of the slider, from the top down.
            const side = i % 2 ? 1 : -1
            sprite = side < 0 ? "zipLeft" : "zipRight"
            y = (Math.floor(i / 2) - 1) * 16
            const open = ease((pull - y + 8) / 16)
            x = side * (3 + open * (13 - y * 0.4 + 8 * ease((t - 0.58) / 0.36)))
            rotation = side * 22 * open
        } else if (i === 6) {
            sprite = "zipPull"
            y = pull + 16 * ease((t - 0.64) / 0.30)
        } else {
            const j = i - 7, side = j % 2 ? 1 : -1
            const age = Math.max(0, t - (f.life - 0.86)) / 0.86
            sprite = files[j]
            opacity *= Math.min(1, age * 10)
            x = side * (j < 2 ? 34 : 16) * age * (2 - age)
            y = -10 + 94 * age * age - 28 * age
            rotation = side * (j < 2 ? 146 : 248) * age
            fold = 0.72 + 0.28 * Math.cos(age * 10)
        }
        break
    }
    case "video": {
        // Pay out one frame at a time. Only the leading frame is foreshortened.
        const length = Math.min(4, 1 + t * 6)
        const open = Math.max(0, Math.min(1, length - i))
        const tear = Math.max(0, (t - 0.68 - i * 0.025) / 0.68)
        const lane = i - 1.5
        sprite = "filmFrame"
        x = 16 * (i + open / 2 - length / 2) + lane * 9 * tear
        y = 60 * tear * tear - (33 + (i % 2) * 24) * tear
        scale = Math.max(0.01, open)
        fold = 1 / scale
        opacity *= Math.min(1, open * 5)
        rotation = (i % 2 ? 1 : -1) * (62 + i * 24) * tear
        break
    }
    case "audio": {
        const age = t - (f.life - 0.76)
        x = (i - 2) * 10
        if (age < 0) {
            sprite = "band"
            const pinch = ease(1 + age / 0.11)
            scale = 1.5 - pinch * 0.9
            fold = 0.82 + 0.5 * Math.sin(t * 19 - i * 1.7) * (1 - pinch)
            y = (12 - 7 * scale * fold) * (1 - pinch) - 4 * pinch
        } else {
            const rise = age / 0.76
            sprite = i % 2 ? "eighth" : "note"
            scale = 0.6 + 0.48 * ease(rise * 4)
            x += (i - 2) * 4 * rise + 4 * Math.sin(rise * 7 + i) * rise
            y = -4 - (i % 2 ? 66 : 48) * rise
            rotation = 18 * Math.sin(7 * rise + i) * rise
        }
        break
    }
    case "print": {
        // The nozzle and each pass share a clock. Keep bead height constant
        // while extruding alternating rows from opposite ends of the vase.
        const pass = Math.max(0, (t - 0.08) / 0.13)
        const head = i === layers.length
        const row = head ? Math.min(i - 1, Math.floor(pass)) : i
        const span = layers[row], direction = row % 2 ? -1 : 1
        const progress = ease((pass - row) / 0.8)
        y = 12 - row * 3.5
        if (head) {
            sprite = "nozzle"
            const step = ease((pass - row - 0.8) / 0.2)
            const next = layers[row + 1] || span
            x = direction * (span * (progress - 0.5) + (next - span) * step / 2)
            y -= 9.75 + 3.5 * step + 11 * ease((pass - i) / 1.6)
        } else {
            sprite = "printLayer"
            x = direction * span * (progress - 1) / 2
            scale = Math.max(0.02, span * progress / 14)
            fold = 3.5 / (3 * scale)
            opacity *= Math.min(1, progress * 10)
            y += 0.5 * scale * fold - 6 * ease((t - 1.32) / 0.38)
        }
        break
    }
    case "image": {
        const col = i % 4 - 1.5, row = Math.floor(i / 4) - 1
        const age = Math.max(0, (t - 0.18) / 0.88)
        const push = age * (2 - age)
        sprite = "pixel"
        x = col * (8 + 16 * push) - row * 3 * push
        y = row * (8 + 19 * push) + (i % 2 ? 4 : -4) * push + age * (30 * age - 20)
        rotation = (i % 2 ? 1 : -1) * (76 + i * 7) * age
        scale = 1.25 - 0.56 * age
        break
    }
    case "torrent": {
        const dock = ease((t - 0.035 * i) / 0.52)
        sprite = "block"
        x = f.vx * (1 - dock) + arrow[2 * i] * 9 * dock
        y = f.vy * (1 - dock) + arrow[2 * i + 1] * 9 * dock + 4 * ease((t - 0.92) / 0.16)
        rotation = (i % 2 ? 1 : -1) * 70 * (1 - dock)
        break
    }
    }
    if (bit.sprite !== sprite)
        bit.sprite = sprite
    bit.x = f.x + f.unit * x
    bit.y = f.y + f.unit * y
    bit.scale = f.unit * scale
    bit.fold = fold
    bit.rotation = rotation
    bit.opacity = opacity
    return true
}
