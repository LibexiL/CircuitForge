package com.libexil.circuitforge

import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import android.view.View
import android.webkit.JavascriptInterface
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import org.json.JSONObject

/**
 * Hosts the CircuitForge app (HTML + JavaScript in assets/www) in a WebView.
 * Everything runs offline. The page talks to Android through the "Android" object below
 * to save and open .cfb build files with the system file picker.
 */
class MainActivity : Activity() {
    private lateinit var web: WebView
    private var pendingSave: String? = null
    private var pendingSaveName: String = "build.cfb"

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this)
        web.setBackgroundColor(Color.parseColor("#111215"))
        web.overScrollMode = View.OVER_SCROLL_NEVER
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true      // keeps the editor's build and My builds between launches
            allowContentAccess = false
            setSupportZoom(false)
            builtInZoomControls = false
            displayZoomControls = false
            mediaPlaybackRequiresUserGesture = true
        }
        web.webChromeClient = WebChromeClient()
        web.webViewClient = object : WebViewClient() {
            // The app never leaves its own pages; any other link opens in the browser.
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val url = request.url
                if (url.scheme == "file" && url.path?.startsWith("/android_asset/www/") == true) return false
                try { startActivity(Intent(Intent.ACTION_VIEW, url)) } catch (_: Exception) {}
                return true
            }
        }
        web.addJavascriptInterface(Bridge(), "Android")
        setContentView(web)
        if (savedInstanceState != null) web.restoreState(savedInstanceState)
        else web.loadUrl("file:///android_asset/www/index.html")
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        web.saveState(outState)
    }

    override fun onPause() {
        web.evaluateJavascript("window.CFApp && CFApp.pause()", null)
        super.onPause()
    }

    @Deprecated("Still the simplest way to handle back on all supported versions")
    override fun onBackPressed() {
        web.evaluateJavascript("window.CFApp ? CFApp.back() : false") { result ->
            if (result != "true") {
                @Suppress("DEPRECATION")
                super.onBackPressed()
            }
        }
    }

    override fun onDestroy() {
        web.destroy()
        super.onDestroy()
    }

    private fun js(call: String) = runOnUiThread { web.evaluateJavascript(call, null) }

    inner class Bridge {
        @JavascriptInterface
        fun saveFile(name: String, text: String) {
            pendingSave = text
            pendingSaveName = name
            runOnUiThread {
                val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "application/octet-stream"
                    putExtra(Intent.EXTRA_TITLE, name)
                }
                try {
                    startActivityForResult(intent, REQ_SAVE)
                } catch (e: Exception) {
                    js("CFApp.fileSaved(false, " + JSONObject.quote("No file app to save with: " + e.message) + ")")
                }
            }
        }

        @JavascriptInterface
        fun openFile() {
            runOnUiThread {
                val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "*/*"
                }
                try {
                    startActivityForResult(intent, REQ_OPEN)
                } catch (e: Exception) {
                    js("CFApp.fileSaved(false, " + JSONObject.quote("No file app to open with: " + e.message) + ")")
                }
            }
        }

        @JavascriptInterface
        fun ready() {}
    }

    @Deprecated("Activity results without androidx")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        @Suppress("DEPRECATION")
        super.onActivityResult(requestCode, resultCode, data)
        val uri = data?.data
        when (requestCode) {
            REQ_SAVE -> {
                val text = pendingSave
                pendingSave = null
                if (resultCode != RESULT_OK || uri == null || text == null) return
                try {
                    contentResolver.openOutputStream(uri, "wt")!!.use { it.write(text.toByteArray(Charsets.UTF_8)) }
                    js("CFApp.fileSaved(true, " + JSONObject.quote("Saved " + displayName(uri, pendingSaveName)) + ")")
                } catch (e: Exception) {
                    js("CFApp.fileSaved(false, " + JSONObject.quote("Couldn't save: " + e.message) + ")")
                }
            }
            REQ_OPEN -> {
                if (resultCode != RESULT_OK || uri == null) return
                try {
                    val bytes = contentResolver.openInputStream(uri)!!.use { it.readBytes() }
                    if (bytes.size > 5_000_000) throw IllegalStateException("that file is too big to be a build")
                    val text = String(bytes, Charsets.UTF_8)
                    js("CFApp.fileOpened(" + JSONObject.quote(text) + ", " + JSONObject.quote(displayName(uri, "build")) + ")")
                } catch (e: Exception) {
                    js("CFApp.fileSaved(false, " + JSONObject.quote("Couldn't open: " + e.message) + ")")
                }
            }
        }
    }

    private fun displayName(uri: Uri, fallback: String): String {
        try {
            contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
                if (c.moveToFirst()) return c.getString(0) ?: fallback
            }
        } catch (_: Exception) {}
        return fallback
    }

    companion object {
        private const val REQ_SAVE = 41
        private const val REQ_OPEN = 42
    }
}
