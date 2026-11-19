package com.haramaty.zvika.milon;

/**
 * The app opens https://milonhareaya.web.app in the browser as a Trusted Web Activity (android-browser-helper's
 * LauncherActivity, configured in AndroidManifest.xml). The class only keeps the old launcher activity's name: home
 * screen icons point at it, and some launchers drop an icon whose activity is gone (docs/plan-android-twa.md 3).
 * Until 19/11/2026 it was a WebView of http://18.159.236.82/milon under a toolbar of its own.
 */
public class MainActivity extends com.google.androidbrowserhelper.trusted.LauncherActivity {
}
