# Signing Android APKs with Zvika's keystore — instructions for Claude

Give this file to a Claude instance that needs to sign an APK (any app, not only Milon).

## The key material (do not move, copy into repos, or commit)

| Item | Location |
|---|---|
| Keystore | `C:\Zvika\PycharmProjects\milon\android\key\zvika.keystore` |
| Alias | `Zvika` |
| Passwords | `storePassword` / `keyPassword` in `C:\Zvika\PycharmProjects\milon\android\keystore.properties` |

Rules:
- **Never print, echo, log, or write the passwords** into any file, script, commit, or chat message. Read them from `keystore.properties` at runtime, or let the tool prompt for them.
- Never commit the keystore, `keystore.properties`, or any file that contains the passwords. In another project, reference the keystore by its absolute path. Don't copy it.
- Don't create a new keystore or change the existing one without asking. Losing this key or replacing it means the existing Play apps can't be updated.
- Don't run git commit or Play upload tasks unless the user asks.
- Write helper scripts in bash or Python, never PowerShell `.ps1`.

## Case A: the app is a Gradle project you can build (preferred)

Configure release signing so `./gradlew assembleRelease` outputs a signed APK. Add this to the app module's `build.gradle` (Groovy):

```groovy
def keystoreProperties = new Properties()
def keystorePropertiesFile = file("C:/Zvika/PycharmProjects/milon/android/keystore.properties")
if (keystorePropertiesFile.exists()) {
    keystoreProperties.load(new FileInputStream(keystorePropertiesFile))
}

android {
    signingConfigs {
        release {
            storeFile file("C:/Zvika/PycharmProjects/milon/android/key/zvika.keystore")
            storePassword keystoreProperties['storePassword']
            keyAlias keystoreProperties['keyAlias']
            keyPassword keystoreProperties['keyPassword']
        }
    }
    buildTypes {
        release {
            signingConfig signingConfigs.release
        }
    }
}
```

For `build.gradle.kts` (Kotlin DSL), write the same thing using `java.util.Properties()`, `file(...)`, `create("release") { ... }` and `getByName("release") { signingConfig = signingConfigs.getByName("release") }`.

Then:
```bash
./gradlew assembleRelease
# output: app/build/outputs/apk/release/app-release.apk
```

## Case B: you already have an unsigned (or differently signed) APK

Use `zipalign` and `apksigner` from the Android SDK build-tools. Find them first. `local.properties` points to `C:\Users\Zvika\AppData\Local\Android\Sdk`, but that path may not exist any more, so search for them:
```bash
ls "$ANDROID_HOME"/build-tools/ 2>/dev/null
ls /c/Users/*/AppData/Local/Android/Sdk/build-tools/ 2>/dev/null
```
If build-tools isn't installed, stop and tell the user. Don't install SDK components without asking.

Then, with `BT=<path to build-tools/<version>>`:

```bash
# 1. zipalign (must come BEFORE signing with apksigner)
"$BT/zipalign" -p -f 4 input-unsigned.apk aligned.apk

# 2. sign. "--ks-pass stdin" keeps the password off the command line and out of logs
grep '^storePassword=' /c/Zvika/PycharmProjects/milon/android/keystore.properties | cut -d= -f2- | \
  "$BT/apksigner" sign \
    --ks /c/Zvika/PycharmProjects/milon/android/key/zvika.keystore \
    --ks-key-alias Zvika \
    --ks-pass stdin \
    --out output-signed.apk \
    aligned.apk
```
If `keyPassword` is different from `storePassword`, apksigner will ask for the key password as well. In that case, stop and ask the user to run the command themselves (`! <command>`) instead of putting the password on the command line.

Notes:
- A re-signed APK that was previously signed by someone else can't update an app that was installed with the old signature. The user has to uninstall it first.
- The sign step removes old signatures. If the APK was modified after it was signed, rebuild or re-zipalign it before signing.

## Verify (always do this before reporting success)

```bash
"$BT/apksigner" verify --verbose --print-certs output-signed.apk
```
Check that the verify passes and that the certificate DN/SHA-256 is the same as the keystore's:
```bash
keytool -list -v -keystore /c/Zvika/PycharmProjects/milon/android/key/zvika.keystore -alias Zvika
```
(`keytool` will prompt for the password, so ask the user to run it with `! ` if needed.)

## Google Play notes

- To upload an update, the `versionCode` has to be higher than every earlier upload of that app.
- If the app uses Play App Signing, this keystore is the **upload key**. Google re-signs the APK for distribution, so the certificate on users' devices is Google's, not this one.
- The Milon project uploads with the Gradle Play Publisher plugin (`./gradlew publishReleaseApk`, which needs `key/service-account.json`). Only set that up for another app if the user asks.
