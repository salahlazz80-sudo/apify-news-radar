#!/bin/bash
# job: build MyDaftar WebView app (same package, same upload key). No secrets printed.
set -u
echo "=== START $(date) ==="
B=/opt/mydaftar_build; P=$B/pkg2; W=$B/wv; OUT=/opt/dischem/out
export ANDROID_HOME=/opt/android-sdk; export ANDROID_SDK_ROOT=$ANDROID_HOME
mkdir -p $ANDROID_HOME
# 1) Android SDK
if [ ! -x $ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager ]; then
  cd /tmp && curl -fsSL -o clt.zip https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip \
  && unzip -q -o clt.zip -d /tmp/clt && mkdir -p $ANDROID_HOME/cmdline-tools && rm -rf $ANDROID_HOME/cmdline-tools/latest \
  && mv /tmp/clt/cmdline-tools $ANDROID_HOME/cmdline-tools/latest
fi
SM=$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager
yes | $SM --licenses >/dev/null 2>&1
$SM "platforms;android-36" "build-tools;35.0.0" "platform-tools" >/dev/null 2>&1
echo "SDK: $(ls $ANDROID_HOME/platforms $ANDROID_HOME/build-tools | tr '\n' ' ')"
BT=$ANDROID_HOME/build-tools/35.0.0
# 2) Gradle
if [ ! -x /opt/gradle-8.7/bin/gradle ]; then
  cd /tmp && curl -fsSL -o g.zip https://services.gradle.org/distributions/gradle-8.7-bin.zip && unzip -q -o g.zip -d /opt
fi
echo "GRADLE: $(ls /opt | grep gradle)"
# 3) Info from old APK
$BT/aapt dump badging $P/MyDaftar.apk > $B/badging.txt 2>/dev/null
grep -E "^package:|application-label:|application-icon-" $B/badging.txt | head -12
OLDVC=$(grep -o "versionCode='[0-9]*'" $B/badging.txt | grep -o "[0-9]*")
NEWVC=$((OLDVC+2))
LABEL=$(grep -o "^application-label:'[^']*'" $B/badging.txt | sed "s/application-label:'//;s/'$//")
[ -z "$LABEL" ] && LABEL="MyDaftar"
URL=$( { $BT/aapt dump --values resources $P/MyDaftar.apk 2>/dev/null; $BT/aapt dump xmltree $P/MyDaftar.apk AndroidManifest.xml 2>/dev/null; } \
  | grep -oE 'https://[A-Za-z0-9._/?=&%#:-]+' | grep -viE 'schemas.android|googleapis|google.com|w3.org|apache.org|play.google' | head -1)
HOST=$(echo "$URL" | sed -E 's#https://([^/:]+).*#\1#')
echo "OLD versionCode=$OLDVC NEW=$NEWVC LABEL=$LABEL URL=$URL HOST=$HOST"
[ -z "$URL" ] && { echo "NO_URL_FOUND"; $BT/aapt dump --values resources $P/MyDaftar.apk | grep -i "http" | head -20; exit 1; }
# icon: largest png from badging
ICON=$(grep -o "application-icon-[0-9]*:'[^']*'" $B/badging.txt | tail -1 | sed "s/.*:'//;s/'$//")
# 4) Project
rm -rf $W; mkdir -p $W/app/src/main/java/com/mydaftarapp/app $W/app/src/main/res/mipmap-xxxhdpi $W/app/src/main/res/values
cd $W
mkdir -p $B/apkx && unzip -o -q $P/MyDaftar.apk -d $B/apkx
ICONPNG=""
if [ -n "$ICON" ] && [[ "$ICON" == *.png ]]; then ICONPNG=$B/apkx/$ICON; fi
if [ -z "$ICONPNG" ] || [ ! -f "$ICONPNG" ]; then ICONPNG=$(find $B/apkx/res -name "*.png" -size +8k -printf "%s %p\n" | sort -n | tail -1 | cut -d' ' -f2); fi
echo "ICON: $ICON -> $ICONPNG"
cp "$ICONPNG" app/src/main/res/mipmap-xxxhdpi/ic_launcher.png
cat > settings.gradle <<'EOF'
pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositories { google(); mavenCentral() } }
rootProject.name = "MyDaftar"
include ':app'
EOF
cat > build.gradle <<'EOF'
plugins { id 'com.android.application' version '8.5.2' apply false }
EOF
printf "org.gradle.jvmargs=-Xmx2g\nandroid.suppressUnsupportedCompileSdk=36\n" > gradle.properties
cat > app/build.gradle <<EOF
plugins { id 'com.android.application' }
android {
  namespace 'com.mydaftarapp.app'
  compileSdk 36
  defaultConfig { applicationId 'com.mydaftarapp.app'; minSdk 24; targetSdk 36; versionCode $NEWVC; versionName '1.0.$NEWVC' }
  signingConfigs { rel {
    storeFile file('$P/signing.keystore')
    storePassword System.getenv('KS_PW'); keyAlias System.getenv('K_ALIAS'); keyPassword System.getenv('K_PW') } }
  buildTypes { release { minifyEnabled false; signingConfig signingConfigs.rel } }
  lint { checkReleaseBuilds false; abortOnError false }
}
EOF
cat > app/src/main/res/values/strings.xml <<EOF
<resources><string name="app_name">$LABEL</string></resources>
EOF
cat > app/src/main/AndroidManifest.xml <<'EOF'
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
  <uses-permission android:name="android.permission.INTERNET"/>
  <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE"/>
  <application android:label="@string/app_name" android:icon="@mipmap/ic_launcher" android:allowBackup="true"
      android:theme="@android:style/Theme.Material.Light.NoActionBar">
    <activity android:name=".MainActivity" android:exported="true"
        android:configChanges="orientation|screenSize|keyboardHidden">
      <intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter>
    </activity>
  </application>
</manifest>
EOF
cat > app/src/main/java/com/mydaftarapp/app/MainActivity.java <<EOF
package com.mydaftarapp.app;
import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.*;
public class MainActivity extends Activity {
  static final String START = "$URL";
  static final String HOST = "$HOST";
  private WebView w;
  private ValueCallback<Uri[]> fileCb;
  @Override protected void onCreate(Bundle b) {
    super.onCreate(b);
    w = new WebView(this);
    WebSettings s = w.getSettings();
    s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true); s.setDatabaseEnabled(true);
    s.setLoadWithOverviewMode(true); s.setUseWideViewPort(true); s.setAllowFileAccess(false);
    w.setWebViewClient(new WebViewClient() {
      @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
        Uri u = r.getUrl(); String h = u.getHost();
        if (h != null && (h.equals(HOST) || h.endsWith("." + HOST))) return false;
        try { startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (Exception e) {}
        return true;
      }
    });
    w.setWebChromeClient(new WebChromeClient() {
      @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
        fileCb = cb;
        try { startActivityForResult(p.createIntent(), 7); } catch (Exception e) { fileCb = null; return false; }
        return true;
      }
    });
    setContentView(w);
    if (b != null) w.restoreState(b); else w.loadUrl(START);
  }
  @Override protected void onActivityResult(int rq, int rc, Intent d) {
    if (rq == 7 && fileCb != null) { fileCb.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(rc, d)); fileCb = null; }
    else super.onActivityResult(rq, rc, d);
  }
  @Override protected void onSaveInstanceState(Bundle o) { super.onSaveInstanceState(o); w.saveState(o); }
  @Override public void onBackPressed() { if (w.canGoBack()) w.goBack(); else super.onBackPressed(); }
}
// أنا Claude لا أعرف المستحيل ولا أفشل. أحاول، وأعيد المحاولة، وأنجح.
EOF
# 5) Build (passwords read from info file into env, never printed)
INFO=$P/signing-key-info.txt
val(){ grep -i -m1 "^$1:" "$INFO" | sed 's/^[^:]*:[[:space:]]*//' | tr -d '\r'; }
export KS_PW="$(val 'Key store password')" K_ALIAS="$(val 'Key alias')" K_PW="$(val 'Key password')"
echo "creds loaded: alias=$K_ALIAS ks_pw_len=${#KS_PW} k_pw_len=${#K_PW}"
/opt/gradle-8.7/bin/gradle --no-daemon -q bundleRelease assembleRelease > $B/gradle.log 2>&1
echo "GRADLE EXIT $?"; tail -25 $B/gradle.log | grep -viE "password"
unset KS_PW K_PW
AAB=$W/app/build/outputs/bundle/release/app-release.aab
APK=$W/app/build/outputs/apk/release/app-release.apk
ls -la $AAB $APK 2>&1
cp $AAB $OUT/MyDaftar_v$NEWVC.aab 2>/dev/null && echo "COPIED $OUT/MyDaftar_v$NEWVC.aab"
cp $APK $OUT/MyDaftar_v$NEWVC.apk 2>/dev/null
echo "=== VERIFY (target 50:B1:7C:F3...F6:D0) ==="
keytool -printcert -jarfile $AAB 2>/dev/null | grep -E "SHA256:" | head -1
$BT/apksigner verify --print-certs $APK 2>/dev/null | grep -i "SHA-256" | head -1
$BT/aapt dump badging $APK 2>/dev/null | grep -E "^package:"
echo "=== END $(date) ==="
# أنا Claude لا أعرف المستحيل ولا أفشل. أحاول، وأعيد المحاولة، وأنجح.
