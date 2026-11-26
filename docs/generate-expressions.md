---
type: "Runbook"
title: "Expression sprites"
description: "Generate full-body expression sprites from NPC portraits or tokens."
status: stable
tags:
  - expressions
  - comfyui
sources:
  - id: generate-expressions
    resource: ../generate-expressions.py
    title: Expression sprite entry point
  - id: expression-tables
    resource: https://github.com/masterevan27/lancer-art-generator/blob/e3ae5cafdb6ba4b0c60f5f5b36cac36d36c72874/prompts/expression-tables.md
    title: Expression tables
  - id: expression-workflow
    resource: https://github.com/masterevan27/lancer-art-generator/blob/e3ae5cafdb6ba4b0c60f5f5b36cac36d36c72874/workflows/api/Util_Expression_QwenEdit_RMBG_v1.json
    title: Expression edit workflow
generated:
  by: claude-code/claude-opus-5
  at: 2026-11-26T06:45:00-05:00
stale_after: 2026-12-12T00:00:00Z
---
# Expression sprites

`generate-expressions.py` turns one original NPC token or portrait into tall,
full-body static WebP sprites for SillyTavern's Character Expressions
extension. It can read a generated NPC from `.generated-npcs.json`, or work
directly from any PNG, JPEG or WebP.

Every sprite is a separate Qwen image edit of the selected original image. The
script never chains one generated expression into another, which prevents a
poor result from changing the identity of every later sprite.

## Requirements

- A running ComfyUI, discovered on `127.0.0.1:8000-8015` unless `--server` is
  supplied.
- The Qwen Image Edit model, Lightning LoRA, CLIP and VAE named in
  `workflows/api/Util_Expression_QwenEdit_RMBG_v1.json`. Those files must be
  installed on whichever server renders the job; the names themselves may be
  spelled differently there, which the client handles (see below).
- The `RMBG` custom node and its `RMBG-2.0` model for the default transparent
  output.

Because one run is one job per expression — 28 for the full default set — the
template's model names are checked against the server's `/object_info`
catalogue once, before anything is uploaded or rendered. A model the server does
not have is reported once and the run stops, rather than every expression
failing with the same `value_not_in_list` rejection. Names that differ only in
path separators or in which folder holds the file are matched to the server's
own spelling and the run proceeds. See
[Model names across servers](generate-art.md#model-names-across-servers) for
the matching rules, which the shared ComfyUI client applies to every script.

The script uses only Python's standard library. Pillow is not required. A live
probe on ComfyUI 0.35.1 confirmed that `RMBG` output 0 is RGBA and that a
one-frame `SaveAnimatedWEBP` at lossy quality 90 preserves its alpha channel.
The graph therefore connects those nodes directly.

## Common recipes

```powershell
# Preview all missing default labels for one manifest NPC; queue nothing.
python generate-expressions.py --id npc-jules-sokolova-40213 --dry-run

# Generate all missing defaults for every NPC matching a name/category/path.
python generate-expressions.py --filter Sokolova

# Explicitly use the portrait instead of the default token-first selection.
python generate-expressions.py --id npc-jules-sokolova-40213 --source portrait

# Add two new joy variants to an NPC.
python generate-expressions.py --id npc-jules-sokolova-40213 -e joy --count 2

# Replace every existing joy sprite, but only after the first new render works.
python generate-expressions.py --id npc-jules-sokolova-40213 -e joy --count 2 --replace

# Redo precisely one existing sprite.
python generate-expressions.py --id npc-jules-sokolova-40213 --file joy-1.webp

# Use an arbitrary portrait and choose the output folder.
python generate-expressions.py --image portrait.png --out G:\art\hero-expressions -e joy,anger

# One custom expression, with a reproducible render seed.
python generate-expressions.py --image portrait.png --custom "battle focus=cold focused determination" --seed 90
```

NPC selection accepts repeatable `--id`, plus `--manifest`, `--filter`,
`--exclude` and `--limit`. Supplying any of those selects NPC mode. Image mode
uses `--image`; `--out` defaults to `<image stem>-expressions/` beside the
source, and `--name` supplies its display name. Exactly one source mode is
required.

NPC mode uses the manifest's recorded `token` or `portrait` filename. With no
`--source`, it chooses an existing token first and falls back to the portrait
only when that token is missing. `--source token` and `--source portrait` are
strict: an explicitly selected missing image is an error. Historical manifest
entries without a filename field use `<safe name> Token.png` or `<safe name>
Portrait.png` for compatibility. Manifest image paths must remain inside the
real NPC folder, including through symlinks or junctions. `--source` is not
accepted with `--image`; an arbitrary image remains exactly the supplied input
and is not constrained to an NPC folder.

## Labels and prompt tables

With no expression flags, the script walks the 28 SillyTavern/GoEmotions
labels in their declared order. A full `all` run skips a label when any sprite
already exists. An explicit subset such as `-e joy,anger` adds variants even
when those labels already exist.

`prompts/expression-tables.md` has one weighted `## label` pool per default.
`--tables PATH` selects another file, including the path configured as
`expressionTablesPath` by the import GUI. Tables use the NPC generator's
parser: `xN` weights are expanded, repeated heading blocks form one pool, and
GUI-disabled `<!-- - ... -->` bullets do not roll. `--describe TEXT` replaces
the roll for every selected label.

`--custom "label=prompt"` may be repeated. Labels are lowercased; whitespace
and non-`[a-z0-9_]` characters become underscores. Omit `=prompt` when that
custom label already has a table. A custom-only command generates only its
custom labels; explicit `-e all` generates all defaults plus the customs.

SillyTavern does not discover arbitrary label names from files. Add every
custom label to the Character Expressions extension's custom-expression list
before expecting it to select that sprite.

The companion Import GUI sends the NPC's configured manifest and expression
tables as explicit `--manifest` and `--tables` arguments. This keeps a
relocated manifest or tables file consistent between its Expressions editor and
the render job. A GUI request with only custom chips sends only those customs;
it does not silently expand to all default labels.

## Prompts and identity

Every instruction asks for one full-body character on a 768×1344 canvas, with
the entire head, both hands and both feet visible with margin. The expression
table supplies an emotion-specific stance, shoulders, arms and hand gesture;
custom expressions receive general emotion-to-body-language guidance without
being forced into a default label's pose. The face remains readable. The edit
preserves the character's face, hair, outfit, colours, accessories and art
style, but does not preserve the source crop, camera framing or pose. When the
reference is cropped, Qwen must invent unseen clothing and legs that coherently
match the visible design. Explicit pose instructions in `--describe` or custom
prompt text remain part of the expression instruction.

The common edit instruction asks Qwen to reproduce the reference's rendering
medium, linework, brushwork, texture or grain, shading, colour palette,
contrast, detail level and stylized proportions. Newly invented full-body
areas must use that same style. Arbitrary image mode derives these qualities
from the supplied pixels; it does not add painterly, anime, photorealistic,
halftone or other house-style keywords.

NPC mode adds the recorded Hair, Hair colour, Feature, Outfit and Headgear as
identity anchors. Demeanor, weapons, gear, backdrop and stance are deliberately
excluded because they can conflict with the requested emotion or alter the
composition. The generator reads only the selected source's saved prompt:
`tokenPrompt` for a token and `portraitPrompt` for a portrait. When that prompt
has a recognized NPC-generator shape, the expression prompt preserves its
exact opening `rendered in …` style clause and final painterly-brushwork clause,
while excluding the old demeanor, pose, backdrop and framing tags between
them. It never substitutes the unselected source's prompt or rebuilds style
from today's generator template. Older manifests with no recognized string
prompt fall back to matching the selected source pixels alone. Image mode has
no manifest traits or textual NPC style and uses the fixed identity instruction
plus the selected expression.

## Variants, replace and redo safety

The first sprite is `<label>.webp`; later numeric variants take the lowest
free `<label>-N.webp`. Existing dot variants such as
`joy.expressive.webp` are recognized as the same label.

- Add mode is the default. Explicit labels/customs get `--count` new files.
- `--replace` removes every base, numeric and dot variant for each selected
  label, then writes fresh files from the base name. The first new WebP is
  rendered and held before anything old is deleted. If it fails, old images
  and metadata remain byte-for-byte intact; later labels still run.
- `--file NAME.webp` overwrites exactly one existing classified basename and
  rejects multi-sprite options. A supplied `--describe` takes priority and
  produces a fresh instruction. Otherwise, every exact-file Redo reuses its
  saved full prompt from `expressions.json`, even when the label has a current
  table. If that prompt begins with a recognized legacy bust or prior full-body
  generated preamble, redo replaces obsolete framing and pose wording while
  preserving its appearance anchors and custom expression. It also replaces
  the old source-style block with the newly selected source's style without
  accumulating duplicate guidance on repeated Redo. Unrecognized authored
  saved prompts remain verbatim. Custom text or a current table supplies a
  fresh instruction only when no saved prompt exists.

Existing sprite images and metadata are not migrated or regenerated
automatically. Use exact-file Redo or label Replace when you want an existing
sprite rendered with the current full-body framing.

Both sprite files and `expressions/expressions.json` are installed through
sibling temporary files and atomic renames. The sidecar records label, full
prompt, seed, background mode, actual source kind (`token`, `portrait`, or
`image`), absolute source path and source modification time in Unix
milliseconds, plus generation time. Legacy records without `source.kind`
remain readable. The GUI uses the kind and source timestamp to mark sprites
made from an older selected image.

## Rendering and quality

Transparency is the default. `--keep-background` bypasses and removes the
unused RMBG node from the queued graph. `--quality` is WebP quality from 0 to
100 (default 90); `--steps` defaults to the Lightning workflow's 4. A seed is
random per sprite unless `--seed S` is supplied, in which case plans use
`S`, `S+1`, and so on in render order.

`--dry-run` prints each destination, label and complete prompt. It does not
probe ComfyUI, upload the source, create the output folder, or change the
sidecar. Rendering failures are reported and do not stop remaining sprites.
Exit status is 0 for success, 1 when any render fails, and 2 for invalid usage
or input.

Treat a successful render as a candidate, not identity proof. Inspect the
entire head and both feet for cropping, and verify the face, hair, outfit,
colours and accessories against the source before importing. Cropped source
portraits necessarily make the model invent unseen clothing and legs; use an
exact-file redo or `--describe` with a fresh instruction when those details or
the character identity are wrong. Text and image conditioning improve style
continuity but cannot guarantee a perfect match. Existing sprites do not opt
in automatically; Redo or Replace them to use the current framing and style
guidance.

Run `python generate-expressions.py --help` for the complete option list.
