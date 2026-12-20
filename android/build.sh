#!/usr/bin/env bash
set -euo pipefail
: "${TABLETPAD_PASSWORD:?Set a local signing password (at least 6 characters)}"
P=$(cd -- "$(dirname -- "$0")" && pwd)
SDK=${ANDROID_HOME:?Set ANDROID_HOME to your Android SDK directory}
BT="$SDK/build-tools/35.0.0"
mkdir -p "$P/build/classes" "$P/build/dex"
"$BT/aapt" package -f -A "$P/assets" -S "$P/res" -M "$P/AndroidManifest.xml" -I "$SDK/platforms/android-35/android.jar" -F "$P/build/unsigned.apk"
javac --release 8 -classpath "$SDK/platforms/android-35/android.jar" -d "$P/build/classes" "$P/src/org/example/tabletpad/"*.java
"$BT/d8" --min-api 23 --lib "$SDK/platforms/android-35/android.jar" --output "$P/build/dex" "$P/build/classes/org/example/tabletpad/"*.class
(cd "$P/build/dex" && "$BT/aapt" add "$P/build/unsigned.apk" classes.dex)
"$BT/zipalign" -f 4 "$P/build/unsigned.apk" "$P/build/aligned.apk"
if [ ! -f "$P/build/release.keystore" ]; then
 keytool -genkeypair -keystore "$P/build/release.keystore" -storepass:env TABLETPAD_PASSWORD -keypass:env TABLETPAD_PASSWORD -alias tabletpad -keyalg RSA -keysize 2048 -validity 3650 -dname 'CN=Tablet Touchpad' -noprompt
fi
"$BT/apksigner" sign --ks "$P/build/release.keystore" --ks-key-alias tabletpad --ks-pass env:TABLETPAD_PASSWORD --key-pass env:TABLETPAD_PASSWORD --out "$P/build/TabletTouchpad.apk" "$P/build/aligned.apk"
"$BT/apksigner" verify "$P/build/TabletTouchpad.apk"
