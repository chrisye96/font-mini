"""font-mini: GUI and CLI font subsetter.

Import ttf/otf/woff/woff2/ttc, pick the characters you need, export a
mini font next to the source (never modifying it). Character sets are
remembered per font in ~/.font-mini.json so you can come back and add
characters later.

GUI:  font-mini
CLI:  font-mini --font <path> --chars "首页作品" [--format woff2|woff|ttf]
                [--ascii] [--ttc-index N]
"""

from __future__ import annotations

import argparse
import io
import json
import string
import sys
from dataclasses import dataclass
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

# Windows consoles may default to a legacy codepage; without this, CJK
# output prints as mojibake even though subsetting itself is correct.
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

STORE_PATH = Path.home() / ".font-mini.json"
FORMATS = ("woff2", "woff", "ttf")  # ttf = raw sfnt; becomes .otf for CFF outlines
BASIC_LATIN = string.ascii_letters + string.digits + string.punctuation + " "


# --------------------------------------------------------------------------
# Persistence: {"fonts": {"<file name>": "<chars>"}, "last_font": "<path>"}
# --------------------------------------------------------------------------

def load_store() -> dict:
    if STORE_PATH.exists():
        try:
            data = json.loads(STORE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "fonts" in data:
                return data
            # v0 layout was a flat {font name: chars} mapping
            return {"fonts": data, "last_font": ""}
        except (json.JSONDecodeError, OSError):
            pass
    return {"fonts": {}, "last_font": ""}


def save_store(store: dict) -> None:
    STORE_PATH.write_text(
        json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8"
    )


# --------------------------------------------------------------------------
# Core subsetting
# --------------------------------------------------------------------------

def dedupe(chars: str) -> str:
    """Unique characters, whitespace stripped, original order kept."""
    seen: dict[str, None] = {}
    for ch in chars:
        if not ch.isspace():
            seen.setdefault(ch, None)
    return "".join(seen)


def open_font(font_path: Path, ttc_index: int = 0) -> TTFont:
    if font_path.suffix.lower() == ".ttc":
        return TTFont(str(font_path), fontNumber=ttc_index)
    return TTFont(str(font_path))


def require_brotli() -> None:
    try:
        import brotli  # noqa: F401
    except ImportError:  # pragma: no cover - depends on environment
        raise SystemExit(
            "woff2 support needs the brotli package: pip install brotli"
        )


def output_path(font_path: Path, font: TTFont, fmt: str) -> Path:
    stem = font_path.stem
    if stem.endswith("-subset"):
        stem = stem[: -len("-subset")]
    ext = ("otf" if "CFF " in font else "ttf") if fmt == "ttf" else fmt
    return font_path.with_name(f"{stem}-mini.{ext}")


def missing_chars(font: TTFont, chars: str) -> str:
    cmap = font.getBestCmap()
    return "".join(ch for ch in chars if ord(ch) not in cmap)


@dataclass
class SubsetResult:
    output: Path
    kept: str
    skipped: str
    source_bytes: int
    output_bytes: int


def make_subset(
    font_path: Path,
    chars: str,
    fmt: str = "woff2",
    include_ascii: bool = False,
    ttc_index: int = 0,
) -> SubsetResult:
    """Cut a subset containing `chars`; the source file is never touched.

    Characters missing from the source cmap are skipped (reported in the
    result), checked BEFORE anything is written.
    """
    if fmt not in FORMATS:
        raise ValueError(f"format must be one of {FORMATS}")
    if fmt == "woff2":
        require_brotli()

    chars = dedupe(chars + (BASIC_LATIN if include_ascii else ""))
    if include_ascii:
        chars += " "  # dedupe strips whitespace; the space glyph is wanted here

    font = open_font(font_path, ttc_index)
    skipped = missing_chars(font, chars)
    kept = "".join(ch for ch in chars if ch not in skipped)
    if not kept:
        raise ValueError("none of the requested characters exist in the font")

    options = subset.Options()
    options.flavor = fmt if fmt in ("woff", "woff2") else None
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(text=kept)
    subsetter.subset(font)
    font.flavor = options.flavor

    buf = io.BytesIO()
    font.save(buf)
    out = output_path(font_path, font, fmt)
    out.write_bytes(buf.getvalue())

    # Self-check: reopen the mini font; every kept char must have survived.
    mini_cmap = TTFont(str(out)).getBestCmap()
    lost = [ch for ch in kept if ord(ch) not in mini_cmap and not ch.isspace()]
    assert not lost, f"subset lost characters: {lost}"

    return SubsetResult(
        output=out,
        kept=kept,
        skipped=skipped,
        source_bytes=font_path.stat().st_size,
        output_bytes=out.stat().st_size,
    )


def remember(font_path: Path, chars: str) -> None:
    store = load_store()
    store["fonts"][font_path.name] = chars
    store["last_font"] = str(font_path)
    save_store(store)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def run_cli(args: argparse.Namespace) -> None:
    result = make_subset(
        args.font,
        dedupe(args.chars),
        fmt=args.format,
        include_ascii=args.ascii,
        ttc_index=args.ttc_index,
    )
    remember(args.font, result.kept)
    if result.skipped:
        print(f"WARNING: not in source font, skipped: {result.skipped}")
    print(f"chars kept ({len(result.kept)}): {result.kept}")
    print(
        f"{args.font.name}: {result.source_bytes / 1024:.0f} KB -> "
        f"{result.output.name}: {result.output_bytes / 1024:.1f} KB"
    )


# --------------------------------------------------------------------------
# GUI
# --------------------------------------------------------------------------

def run_gui() -> None:  # pragma: no cover - interactive
    import tkinter as tk
    from tkinter import filedialog, messagebox

    store = load_store()

    root = tk.Tk()
    root.title("font-mini — 挑字裁字体")
    root.geometry("620x430")

    tk.Label(root, text="字体文件（原文件不会被修改；ttc 集合取第一个字体）").pack(
        anchor="w", padx=12, pady=(12, 2)
    )
    path_var = tk.StringVar(value=store.get("last_font", ""))
    path_row = tk.Frame(root)
    path_row.pack(fill="x", padx=12)
    tk.Entry(path_row, textvariable=path_var).pack(side="left", fill="x", expand=True)

    tk.Label(root, text="需要保留的字（打字或粘贴，自动去重；按字体记忆上次的字）").pack(
        anchor="w", padx=12, pady=(10, 2)
    )
    text = tk.Text(root, height=6, font=("Microsoft YaHei", 14), undo=True)
    text.pack(fill="both", expand=True, padx=12)

    count_var = tk.StringVar(value="0 个字")
    opts_row = tk.Frame(root)
    opts_row.pack(fill="x", padx=12, pady=(6, 0))
    tk.Label(opts_row, textvariable=count_var, fg="#666").pack(side="right")

    ascii_var = tk.BooleanVar(value=False)
    tk.Checkbutton(
        opts_row, text="附带基础拉丁（a-z 0-9 标点）", variable=ascii_var
    ).pack(side="left")

    fmt_var = tk.StringVar(value="woff2")
    for value, label in (
        ("woff2", "woff2（网页推荐）"),
        ("woff", "woff"),
        ("ttf", "ttf/otf（桌面）"),
    ):
        tk.Radiobutton(opts_row, text=label, variable=fmt_var, value=value).pack(
            side="left", padx=(10, 0)
        )

    status = tk.Label(root, text="", anchor="w", justify="left", fg="#444")
    status.pack(fill="x", padx=12, pady=(6, 0))

    def update_count(_event=None) -> None:
        count_var.set(f"{len(dedupe(text.get('1.0', 'end')))} 个字")

    text.bind("<KeyRelease>", update_count)

    def load_saved_chars() -> None:
        saved = load_store()["fonts"].get(Path(path_var.get()).name, "")
        if saved and not text.get("1.0", "end").strip():
            text.insert("1.0", saved)
            status.config(text=f"已载入上次的 {len(saved)} 个字")
            update_count()

    def browse() -> None:
        picked = filedialog.askopenfilename(
            filetypes=[
                ("Fonts", "*.woff2 *.woff *.ttf *.otf *.ttc"),
                ("All", "*.*"),
            ]
        )
        if picked:
            path_var.set(picked)
            load_saved_chars()

    def import_text_file() -> None:
        picked = filedialog.askopenfilename(
            title="从文本文件提取字符",
            filetypes=[("Text", "*.txt *.md *.html *.json *.csv"), ("All", "*.*")],
        )
        if not picked:
            return
        try:
            content = Path(picked).read_text(encoding="utf-8", errors="ignore")
        except OSError as exc:
            messagebox.showerror("错误", f"读取失败：{exc}")
            return
        merged = dedupe(text.get("1.0", "end") + content)
        text.delete("1.0", "end")
        text.insert("1.0", merged)
        update_count()
        status.config(text=f"已从文件合并字符，共 {len(merged)} 个")

    tk.Button(path_row, text="浏览…", command=browse).pack(side="left", padx=(6, 0))
    tk.Button(path_row, text="从文件提取字…", command=import_text_file).pack(
        side="left", padx=(6, 0)
    )

    def do_subset() -> None:
        font_path = Path(path_var.get())
        if not font_path.exists():
            messagebox.showerror("错误", "字体文件不存在")
            return
        chars = dedupe(text.get("1.0", "end"))
        if not chars and not ascii_var.get():
            messagebox.showerror("错误", "还没有输入任何字")
            return
        try:
            probe = open_font(font_path)
        except Exception as exc:
            messagebox.showerror("错误", f"无法打开字体：{exc}")
            return
        miss = missing_chars(probe, chars)
        if miss:
            if not messagebox.askyesno(
                "有缺字",
                f"这些字不在源字体里，无法保留：{miss}\n跳过它们继续裁剪吗？",
            ):
                return
        try:
            result = make_subset(
                font_path, chars, fmt=fmt_var.get(), include_ascii=ascii_var.get()
            )
        except (ValueError, SystemExit) as exc:
            messagebox.showerror("错误", str(exc))
            return
        remember(font_path, dedupe(chars))
        status.config(
            text=(
                f"完成：{result.output}\n"
                f"{result.source_bytes / 1024:.0f} KB → "
                f"{result.output_bytes / 1024:.1f} KB"
                f"（保留 {len(result.kept)} 个字符"
                f"{'，跳过 ' + result.skipped if result.skipped else ''}）"
            )
        )

    tk.Button(root, text="裁剪子集", command=do_subset, height=2).pack(
        fill="x", padx=12, pady=10
    )

    load_saved_chars()
    root.mainloop()


# --------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        prog="font-mini", description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--font", type=Path, help="font file (GUI opens if omitted)")
    parser.add_argument("--chars", help="characters to keep")
    parser.add_argument(
        "--format", choices=FORMATS, default="woff2",
        help="export format (default woff2; ttf becomes otf for CFF outlines)",
    )
    parser.add_argument(
        "--ascii", action="store_true",
        help="also include Basic Latin letters, digits, and punctuation",
    )
    parser.add_argument(
        "--ttc-index", type=int, default=0,
        help="font index inside a .ttc collection (default 0)",
    )
    args = parser.parse_args()

    if args.font and args.chars is not None:
        run_cli(args)
    elif args.font or args.chars:
        parser.error("CLI mode needs both --font and --chars")
    else:
        run_gui()


if __name__ == "__main__":
    main()
