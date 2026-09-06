#!/usr/bin/env bash
# Меняет клавишу голосового ввода Warp (voice_input_toggle_key).
#
# Зачем: по умолчанию она может стоять на fn — а fn на Mac это ещё и Globe
# (смена раскладки), из-за чего при каждом переключении языка Warp начинает
# запись и ругается "An error occurred while processing your voice input".
#
# Использование:
#   ./warp-voice-key.sh              # поставить alt_right (правый Option)
#   ./warp-voice-key.sh none         # выключить голосовой ввод совсем
#   ./warp-voice-key.sh control_left # любое значение из --list
#   ./warp-voice-key.sh --show       # показать текущее значение
#   ./warp-voice-key.sh --list       # показать допустимые значения
#
# Перед правкой делается резервная копия settings.toml.

set -euo pipefail

TARGET="${1:-alt_right}"

command -v python3 >/dev/null 2>&1 || {
  echo "Нужен python3 (обычно ставится вместе с Xcode Command Line Tools:" >&2
  echo "  xcode-select --install)" >&2
  exit 1
}

python3 - "$TARGET" <<'PY'
import json, os, re, shutil, sys, time

KEY = "voice_input_toggle_key"
# Запасной список, если рядом не нашлось schema-файла Warp.
FALLBACK_ENUM = ["none", "fn", "alt_left", "alt_right", "control_left",
                 "control_right", "super_left", "super_right",
                 "shift_left", "shift_right"]
FALLBACK_PATH = ["agents", "warp_agent", "input"]

HOME = os.path.expanduser("~")
CANDIDATES = [
    ("Warp",         os.path.join(HOME, ".warp", "settings.toml"),
     "/Applications/Warp.app/Contents/Resources/settings_schema.json"),
    ("Warp Preview", os.path.join(HOME, ".warp-preview", "settings.toml"),
     "/Applications/WarpPreview.app/Contents/Resources/settings_schema.json"),
]

target = sys.argv[1]


def find_in_schema(schema):
    """Ищет KEY в JSON-схеме, возвращает (путь_таблицы, допустимые_значения)."""
    stack = [([], schema)]
    while stack:
        path, node = stack.pop()
        if not isinstance(node, dict):
            continue
        props = node.get("properties")
        if isinstance(props, dict):
            if KEY in props:
                leaf = props[KEY]
                enum = leaf.get("enum") if isinstance(leaf, dict) else None
                return path, enum
            for name, sub in props.items():
                stack.append((path + [name], sub))
        for branch in ("definitions", "$defs"):
            if isinstance(node.get(branch), dict):
                for sub in node[branch].values():
                    stack.append((path, sub))
    return None, None


def edit(text, table, value):
    """Правит TOML: меняет значение, или дописывает ключ в нужную таблицу."""
    header = "[" + ".".join(table) + "]"

    line_re = re.compile(r"^([ \t]*)%s([ \t]*=[ \t]*)(\S.*?)([ \t]*)$" % KEY,
                         re.MULTILINE)
    m = line_re.search(text)
    if m:
        old = m.group(3).strip().strip('"').strip("'")
        return line_re.sub(lambda x: '%s%s = "%s"' % (x.group(1), KEY, value),
                           text, count=1), old

    head_re = re.compile(r"^[ \t]*\[%s\][ \t]*$" % re.escape(".".join(table)),
                         re.MULTILINE)
    m = head_re.search(text)
    if m:
        at = m.end()
        return text[:at] + '\n%s = "%s"' % (KEY, value) + text[at:], None

    sep = "" if (text == "" or text.endswith("\n\n")) else \
          ("\n" if text.endswith("\n") else "\n\n")
    return text + sep + '%s\n%s = "%s"\n' % (header, KEY, value), None


found_any = False
for label, settings_path, schema_path in CANDIDATES:
    if not os.path.exists(settings_path):
        continue
    found_any = True

    table, enum = FALLBACK_PATH, FALLBACK_ENUM
    if os.path.exists(schema_path):
        try:
            with open(schema_path, encoding="utf-8") as fh:
                p, e = find_in_schema(json.load(fh))
            if p:
                table = p
            if e:
                enum = e
        except Exception as exc:
            print("  (схему прочитать не удалось: %s — беру значения по "
                  "умолчанию)" % exc)

    if target == "--list":
        print("%s — допустимые значения: %s" % (label, ", ".join(enum)))
        continue

    with open(settings_path, encoding="utf-8") as fh:
        text = fh.read()

    if target == "--show":
        m = re.search(r"^[ \t]*%s[ \t]*=[ \t]*(\S.*)$" % KEY, text, re.MULTILINE)
        print("%s: %s" % (label, m.group(1).strip() if m
                          else "не задано (действует значение по умолчанию)"))
        continue

    if target not in enum:
        print("Значение \"%s\" не поддерживается — Warp принимает для этой "
              "настройки только клавиши-модификаторы: %s"
              % (target, ", ".join(enum)), file=sys.stderr)
        sys.exit(2)

    new, old = edit(text, table, target)
    if new == text:
        print("%s: уже стоит %r — менять нечего." % (label, target))
        continue

    backup = "%s.bak-%s" % (settings_path, time.strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(settings_path, backup)
    with open(settings_path, "w", encoding="utf-8") as fh:
        fh.write(new)

    where = "[" + ".".join(table) + "]"
    print("%s: %s -> %r  (в таблице %s)"
          % (label, ("было %r" % old) if old else "ключ добавлен", target, where))
    print("  файл:   %s" % settings_path)
    print("  бэкап:  %s" % backup)

if not found_any:
    print("Файл settings.toml не найден ни в ~/.warp, ни в ~/.warp-preview.\n"
          "Откройте Warp -> Settings -> кнопка 'Open settings file' — он "
          "создастся, потом запустите скрипт снова.", file=sys.stderr)
    sys.exit(1)

if target not in ("--show", "--list"):
    print("\nГотово. Перезапустите Warp, чтобы настройка подхватилась.")
PY
