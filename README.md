# bestbot

## scripts/warp-voice-key.sh

Меняет клавишу голосового ввода Warp (`voice_input_toggle_key`).

По умолчанию она может стоять на `fn`, а `fn` на Mac — это ещё и Globe
(смена раскладки). Из-за этого при каждом переключении языка Warp начинает
запись голоса и показывает «An error occurred while processing your voice
input».

```sh
./scripts/warp-voice-key.sh              # правый Option (alt_right)
./scripts/warp-voice-key.sh none         # выключить голосовой ввод
./scripts/warp-voice-key.sh --show       # текущее значение
./scripts/warp-voice-key.sh --list       # допустимые значения
```

Скрипт правит `~/.warp/settings.toml` (и `~/.warp-preview/settings.toml`,
если есть), предварительно делая резервную копию. Допустимые значения и путь
до нужной секции берутся из `settings_schema.json` внутри самого Warp.app,
поэтому настройка попадает туда, куда её ждёт ваша версия Warp.

Warp принимает здесь только клавиши-модификаторы, обычные символы
(в том числе `\`) не поддерживаются.
