import json
from pathlib import Path

CONFIG = Path(__file__).with_name("categories.json") 
TEMP_SUFFIXES = {".tmp", ".crdownload", ".part", ".partial", ".download"}
EXTENSIONS = [
    [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".heic", ".tiff"],
    [".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".xls", ".xlsx", ".ppt", ".pptx", ".csv", ".epub"],
    [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm"],
    [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"],
    [".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"],
    [".exe", ".msi", ".dmg", ".deb", ".apk", ".pkg"],
    [".py", ".js", ".ts", ".html", ".css", ".json", ".java", ".cpp", ".c", ".sh"],
]
CATEGORY_NAMES = {
    "ru": ["Картинки", "Документы", "Видео", "Музыка", "Архивы", "Программы", "Код"],
    "en": ["Images", "Documents", "Videos", "Music", "Archives", "Programs", "Code"],
    "es": ["Imágenes", "Documentos", "Vídeos", "Música", "Archivos comprimidos", "Programas", "Código"],
}
def default_categories(lang: str = "ru") -> dict:
    names = CATEGORY_NAMES.get(lang, CATEGORY_NAMES["ru"])
    return {name: list(exts) for name, exts in zip(names, EXTENSIONS)}
def load_categories(lang: str = "ru") -> dict:
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default_categories(lang)
def save_categories(categories: dict) -> None:
    CONFIG.write_text(json.dumps(categories, ensure_ascii=False, indent=2), encoding="utf-8")
def get_category(file: Path, categories: dict, other: str = "Other") -> str:
    ext = file.suffix.lower()
    for name, extensions in categories.items():
        if ext in extensions:
            return name
    return other
def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    counter = 1
    while True:
        candidate = path.with_name(f"{path.stem} ({counter}){path.suffix}")
        if not candidate.exists():
            return candidate
        counter += 1
def plan(folder: Path, categories: dict, other: str = "Other") -> list:
    here = Path(__file__).parent
    skip = {(here / name).resolve() for name in ("core.py", "app.py", "categories.json", "settings.json")}
    moves = []
    for item in sorted(folder.iterdir()):
        if (not item.is_file() or item.name.startswith((".", "~$"))
                or item.suffix.lower() in TEMP_SUFFIXES or item.resolve() in skip):
            continue
        category = get_category(item, categories, other)
        moves.append((item, unique_path(folder / category / item.name)))
    return moves
def move_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(exist_ok=True)
    src.rename(dst)
def undo_move(src: Path, dst: Path) -> None:
    dst.rename(unique_path(src))
    try:
        dst.parent.rmdir() 
    except OSError:
        pass
