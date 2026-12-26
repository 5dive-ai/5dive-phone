#!/usr/bin/env bash
# stub.sh <package> <label> <out.apk> <keystore>: Stub.java as an app of that name.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; BT="$ANDROID_HOME/build-tools/35.0.0"; JAR="$ANDROID_HOME/platforms/android-35/android.jar"
w="$(mktemp -d)"; trap 'rm -rf "$w"' EXIT
cat > "$w/AndroidManifest.xml" <<X
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="$1">
  <uses-permission android:name="android.permission.POST_NOTIFICATIONS"/>
  <queries><package android:name="com.android.chrome"/></queries>
  <application android:label="$2" android:theme="@android:style/Theme.Material.Light.NoActionBar">
    <activity android:name="stub.Stub" android:exported="true"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity>
    <activity android:name="stub.Stub\$Pressed" android:exported="false"/>
  </application>
</manifest>
X
"$BT/aapt2" link -o "$w/a.apk" -I "$JAR" --manifest "$w/AndroidManifest.xml" --min-sdk-version 30 --target-sdk-version 34
javac -Xlint:-options -nowarn -encoding UTF-8 -source 11 -target 11 -classpath "$JAR" -d "$w/cls" "$here/Stub.java"
"$BT/d8" --release --min-api 30 --lib "$JAR" --output "$w" $(find "$w/cls" -name '*.class')
( cd "$w" && zip -q a.apk classes.dex ); "$BT/zipalign" -f 4 "$w/a.apk" "$w/b.apk"
"$BT/apksigner" sign --ks "$4" --ks-pass env:KS_PASS --out "$3" "$w/b.apk"; rm -f "$3.idsig"
