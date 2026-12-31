-- owner and install are supplied by bridge.py. Never remove bindings by key:
-- other plugins and the user may have non-consuming bindings on the same button.
local state = __serpantinum_mrmodel_dragfx
if not install then
    if state and state.owner == owner and state.remove then state.remove() end
    return
end

local period = 10
if not state then
    state = {}
    -- Hyprland keeps repeat timers until config reload. Reuse a single timer.
    state.timer = hl.timer(function() state.sample() end, {timeout = period, type = 'repeat'})
    __serpantinum_mrmodel_dragfx = state
elseif state.owner and state.owner > owner then
    return
elseif state.remove then
    state.remove()
end

-- Existing timers survive a plugin update, including the old period.
state.timer:set_timeout(period)
state.timer:set_enabled(false)

-- A layer transition would move every particle and retain a full-size
-- snapshot on close. Only the particle renderer animates this namespace.
if state.rule then
    state.rule:set_enabled(true)
else
    state.rule = hl.layer_rule({
        match = {namespace = '^serpantinum-plugin-mrmodel[.]dragfx$'},
        no_anim = true,
    })
end

local sequence, elapsed, moved, watching = 0, 0, nil, false
local x, y
local function signal(event)
    -- This is a public compositor event. No file names or MIME data here.
    hl.dispatch(hl.dsp.event(string.format('mrmodel.dragfx %d %s %d %d %d', owner, event, sequence, x, y)))
end

local function finish(event)
    if moved then
        if watching and event == 'release' then
            local p = hl.get_cursor_pos()
            if p then x, y = math.floor(p.x), math.floor(p.y) end
        end
        signal(event)
    end
    state.timer:set_enabled(false)
    moved, watching = nil, false
end

local function press()
    if moved then finish('cancel') end
    local p = hl.get_cursor_pos()
    if not p or hl.is_key_down('Super_L') or hl.is_key_down('Super_R') then return end
    sequence = sequence + 1
    x, y, elapsed = math.floor(p.x), math.floor(p.y), 0
    state.timer:set_enabled(true)
end

state.sample = function()
    elapsed = elapsed + period
    local p = hl.get_cursor_pos()
    if not p or elapsed >= 120000 or hl.is_key_down('Escape') then return finish('cancel') end
    local nx, ny = math.floor(p.x), math.floor(p.y)
    if not moved then
        -- Do not publish clicks or tiny movements. Give the source a frame
        -- after crossing its drag threshold to publish the data offer.
        if (nx - x)^2 + (ny - y)^2 >= 14^2 then moved = elapsed end
        if elapsed > 12000 then finish('cancel') end
        return
    end
    if not watching then
        local age = elapsed - moved
        -- Allow one frame for the drag to start. A fast pointer can outrun
        -- the first Wayland surface; relocate it once, only on a miss.
        if age == 2 * period then
            x, y = nx, ny
            signal('pick')
        elseif age == 10 * period then
            state.timer:set_enabled(false)
            if (nx - x)^2 + (ny - y)^2 >= 12^2 then
                x, y = nx, ny
                signal('late')
            end
        end
        return
    end
    if x ~= nx or y ~= ny then
        x, y = nx, ny
        signal('move')
    end
end

-- Never stream pointer positions before a confirmed wl_data_device.enter.
state.follow = function(id)
    if id ~= sequence or not moved then return end
    if not watching then
        watching = true
        state.timer:set_enabled(true)
    end
    local p = hl.get_cursor_pos()
    if p then x, y = math.floor(p.x), math.floor(p.y) end
    signal('move')
end

local down, up
state.owner = owner
state.remove = function()
    finish('cancel')
    if down then down:remove() end
    if up then up:remove() end
    state.rule:set_enabled(false)
    state.remove, state.sample, state.follow = nil, nil, nil
end
local opts = {non_consuming = true, transparent = true, ignore_mods = true, description = 'Drag FX'}
down = assert(hl.bind('mouse:272', press, opts))
opts.release = true
up = assert(hl.bind('mouse:272', function() finish('release') end, opts))
