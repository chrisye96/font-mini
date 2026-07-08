# font-mini

Cut huge fonts down to just the characters you use. A tiny GUI (and CLI) for
font subsetting, built for the classic CJK webfont problem: a decorative
Chinese font weighs 1 MB+ but your page only renders a dozen characters.

Real-world result that started this project: a 967 KB WOFF2 decorative font
serving 10 navigation characters became **3.4 KB**.

## Features

- **Point-and-click GUI**: pick a font, type or paste the characters you
  need, press one button. No fonttools incantations to remember.
- **Remembers your character set per font**: reopen later, add characters,
  cut again. The original font is never modified.
- **Missing-glyph detection**: characters the source font can't provide are
  reported up front instead of silently dropped.
- **Wide format support**: import `ttf` / `otf` / `woff` / `woff2` / `ttc`
  (collections use a selectable font index); export `woff2`, `woff`, or
  `ttf`/`otf` (extension follows the source's outline type).
- **Optional Basic Latin**: one checkbox to include ASCII letters, digits,
  and punctuation alongside your CJK picks.
- **CLI mode** for scripts and CI.

## Install

Requires Python 3.10+.

```bash
pip install .
```

Or run straight from a clone without installing:

```bash
pip install "fonttools[woff]"
python -m font_mini
```

## Usage

**GUI** (default):

```bash
font-mini
```

**CLI**:

```bash
font-mini --font MyFont.woff2 --chars "首页作品关于联系"
font-mini --font MyFont.ttc --ttc-index 1 --chars "测试" --format ttf
font-mini --font MyFont.otf --chars "首页" --ascii --format woff
```

Output is written next to the source as `<name>-mini.<ext>`. Character sets
are remembered in `~/.font-mini.json`.

## Notes and limitations

- Subsetting a font that is already a subset only works for characters the
  source still contains; the tool warns about anything missing.
- Check your font's license before redistributing subsets. Subsetting does
  not change the license terms of the original font.
- GUI labels are currently Chinese-first (the tool grew out of a CJK
  workflow); the CLI is English.

## 中文速览

把大字体裁成只含你用到的字。选字体 → 打字 → 一键裁剪:原文件不动,
输出 `-mini` 后缀的新文件,用过的字符集按字体记忆,下次追加再裁即可。
支持 ttf/otf/woff/woff2/ttc 导入,woff2/woff/ttf/otf 导出,缺字会提前
警告而不是静默丢失。

## License

MIT
