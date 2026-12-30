-- Keep the original Markdown blocks so math, lists, footnotes and code still
-- go through the normal HTML writer. Labels are text, never heading nodes.
local unnumbered = {proof = true, example = true, remark = true}

local function is_display(inline)
  return inline and inline.t == 'Math' and inline.mathtype == 'DisplayMath'
end

local function add_label(blocks, label, inline)
  local first = blocks[1]
  local strong = pandoc.Strong({pandoc.Str(label)})
  if inline and first and first.t == 'Para' and not is_display(first.content[1]) then
    first.content:insert(1, pandoc.Space())
    first.content:insert(1, strong)
  else
    blocks:insert(1, pandoc.Para({strong}))
  end
end

local function end_proof(blocks)
  local last = blocks[#blocks]
  local square = pandoc.Span({pandoc.Str('□')}, pandoc.Attr('', {'qed'}))
  if last and last.t == 'Para' and not is_display(last.content[#last.content]) then
    last.content:insert(pandoc.Str('\u{00a0}'))
    last.content:insert(square)
  else
    blocks:insert(pandoc.Plain({square}))
  end
end

local function collapse(blocks, caption)
  table.insert(caption, 1, pandoc.RawInline('html', '<details><summary>'))
  table.insert(caption, pandoc.RawInline('html', '</summary>'))
  blocks:insert(1, pandoc.Plain(caption))
  blocks:insert(pandoc.RawBlock('html', '</details>'))
end

-- One step per bullet, in reading order. Introductory prose has no line number.
local function algorithm(div, label, title)
  local line = 0
  local function steps(blocks)
    for _, block in ipairs(blocks) do
      if block.t == 'BulletList' then
        for _, item in ipairs(block.content) do
          line = line + 1
          local id = div.identifier ~= '' and div.identifier .. '-L' .. line or ''
          local attr = pandoc.Attr(id, {'algorithm-line'}, {['data-line'] = tostring(line)})
          local first = item[1]
          if first and (first.t == 'Plain' or first.t == 'Para') then
            first.content = {pandoc.Span(first.content, attr)}
          else
            item:insert(1, pandoc.Plain({pandoc.Span({}, attr)}))
          end
          steps(item)
        end
      end
    end
  end
  steps(div.content)
  local caption = {pandoc.Strong({pandoc.Str(label)})}
  if title then
    table.insert(caption, pandoc.Space())
    table.insert(caption, pandoc.Span({pandoc.Str(title)}))
  end
  if div.classes:includes('collapse') then
    collapse(div.content, caption)
  else
    div.content:insert(1, pandoc.Div({pandoc.Plain(caption)}, pandoc.Attr('', {'algorithm-title'})))
  end
end

function Pandoc(doc)
  local chinese = doc.meta.site_language == 'zh-CN'
  local counters = {statement = 0, algorithm = 0}
  local references, anchors = {}, {}

  local function anchor(block)
    if block.identifier == '' then return end
    local target = '#' .. block.identifier
    anchors[target] = (anchors[target] or 0) + 1
    return target
  end

  local function statement(div)
    local target = anchor(div)
    local kind = div.classes[1]
    if not kind then return end
    local label = doc.meta['statement_' .. kind]
    if not label then return end

    local title, number = div.attributes.title, div.attributes.number
    div.attributes.title, div.attributes.number = nil, nil
    if not number and not unnumbered[kind] then
      local sequence = kind == 'algorithm' and 'algorithm' or 'statement'
      counters[sequence] = counters[sequence] + 1
      number = counters[sequence]
    end
    if number then label = label .. ' ' .. number end
    if target then references[target] = label end
    if kind == 'algorithm' then
      algorithm(div, label, title)
      return div
    end

    div.classes:insert('statement')
    if title then
      label = label .. (chinese and '（' .. title .. '）' or ' (' .. title .. ')')
    end

    local blocks = div.content
    if kind == 'proof' then end_proof(blocks) end
    if kind == 'proof' and div.classes:includes('collapse') then
      collapse(blocks, {pandoc.Str(label)})
    else
      if unnumbered[kind] then label = label .. (chinese and '。' or '.') end
      add_label(blocks, label, unnumbered[kind])
    end
    return div
  end

  -- Number outer blocks first. A second pass resolves even forward references.
  doc.blocks = doc.blocks:walk({
    traverse = 'topdown', Div = statement, Header = function(h) anchor(h) end,
    Span = function(span)
      local target = anchor(span)
      if target and span.classes[1] == 'algorithm-line' then
        references[target] = span.attributes['data-line']
      end
    end
  })
  for target in pairs(references) do
    if anchors[target] > 1 then error('Duplicate statement ID: ' .. target) end
  end
  if counters.statement > 0 or counters.algorithm > 0 or next(references) then
    doc.blocks = doc.blocks:walk({Link = function(link)
      if #link.content > 0 or not link.target:match('^#.') then return end
      local label = references[link.target]
      if label then
        link.content = {pandoc.Str(label)}
        return link
      elseif not anchors[link.target] then
        io.stderr:write('[WARNING] ', PANDOC_STATE.input_files[1], ': Unknown statement reference ', link.target, '\n')
      end
    end})
  end
  return doc
end
