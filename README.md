# Tablet Touchpad

Android-пульт для Linux и Hyprland. Поддерживает жесты, макросы и ввод стилусом.

Для сборки нужны JDK, Android SDK 35 и Build Tools 35.0.0. Задайте `ANDROID_HOME` и пароль подписи `TABLETPAD_PASSWORD`.

```sh
bash android/build.sh
python3 -m unittest discover -s tests
```

[Настройка сервера и подключение](docs/GUIDE.md#подключение-и-сервер). Используйте только доверенную сеть.
