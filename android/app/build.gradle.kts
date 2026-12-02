import java.util.Properties
import java.net.URI

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.ksp)
}

/**
 * Release signing is configured from a private properties file or from CI
 * environment variables. Nothing secret is ever committed: when the values are
 * absent the release build stays unsigned, which keeps public release
 * fail-closed instead of silently shipping a debug-signed bundle.
 */
val keystoreProperties = Properties().apply {
    val file = rootProject.file("keystore.properties")
    if (file.exists()) {
        file.inputStream().use { load(it) }
    }
}

fun signingValue(propertyKey: String, environmentKey: String): String? =
    keystoreProperties.getProperty(propertyKey)?.takeIf { it.isNotBlank() }
        ?: System.getenv(environmentKey)?.takeIf { it.isNotBlank() }

val releaseStoreFile = signingValue("storeFile", "POMP_ANDROID_KEYSTORE_FILE")
val releaseStorePassword = signingValue("storePassword", "POMP_ANDROID_KEYSTORE_PASSWORD")
val releaseKeyAlias = signingValue("keyAlias", "POMP_ANDROID_KEY_ALIAS")
val releaseKeyPassword = signingValue("keyPassword", "POMP_ANDROID_KEY_PASSWORD")
val hasReleaseSigning = releaseStoreFile != null &&
    releaseStorePassword != null &&
    releaseKeyAlias != null &&
    releaseKeyPassword != null

/**
 * One version, named once. The bot hands the APK to the learner as a Telegram
 * document, and the file name is the only place the version survives that
 * trip: Telegram passes the name through untouched and the bot never opens the
 * APK. `app-direct-release.apk` would leave the admin typing the version from
 * memory on every upload, so the artifact carries it instead.
 */
val appVersionName = "1.7.32"
val appVersionCode = 63

val audioCdnOrigin: String = (
    (project.findProperty("POMP_AUDIO_CDN_ORIGIN") as String?)
        ?: System.getenv("POMP_AUDIO_CDN_ORIGIN")
).orEmpty().trim().trimEnd('/')

require(audioCdnOrigin.isEmpty() || audioCdnOrigin.startsWith("https://")) {
    "POMP_AUDIO_CDN_ORIGIN must be an https origin"
}

val apiOrigin: String = (project.findProperty("POMP_API_ORIGIN") as String?)
    ?.trim()
    ?.trimEnd('/')
    .orEmpty()

require(apiOrigin.startsWith("https://")) {
    "POMP_API_ORIGIN must be an https origin. Set it in gradle.properties."
}

// A staging client must never overwrite a learner's production/debug install
// or reuse its credentials. A signed QA variant additionally requires an
// explicit opt-in; normal release variants never inherit a staging origin.
val qaOriginProperty = project.findProperty("POMP_QA_API_ORIGIN") as String?
val qaApiOrigin = qaOriginProperty.orEmpty().trim().trimEnd('/')
val qaBuild = qaOriginProperty != null
val qaReleaseBuild = project.findProperty("POMP_QA_RELEASE") == "1"
require(!qaReleaseBuild || (qaBuild && hasReleaseSigning)) {
    "POMP_QA_RELEASE requires a staging origin and the private release signing configuration"
}
if (qaBuild) {
    val uri = runCatching { URI(qaApiOrigin) }.getOrNull()
    require(uri != null && uri.scheme == "https" && !uri.host.isNullOrBlank() &&
        uri.rawUserInfo == null && uri.rawPath.orEmpty().isEmpty() &&
        uri.rawQuery == null && uri.rawFragment == null && qaApiOrigin != apiOrigin) {
        "POMP_QA_API_ORIGIN must be a distinct https staging origin without credentials or a path"
    }
}

// A QA build may trust one extra CA, so it can reach an owned local HTTPS
// test server (NXT-001 3.2 measurements; android/README.md). It needs a QA
// origin, and a QA invocation builds no production variant, so no store or
// production build can ever trust it. The CA file stays outside the repo.
val qaTrustedCa = (project.findProperty("POMP_QA_TRUSTED_CA") as String?)?.trim().orEmpty()
require(qaTrustedCa.isEmpty() || (qaBuild && file(qaTrustedCa).isFile)) {
    "POMP_QA_TRUSTED_CA needs POMP_QA_API_ORIGIN and an existing PEM file"
}
val qaTrustDir = layout.buildDirectory.dir("generated/qaTrust").get().asFile
if (qaTrustedCa.isNotEmpty()) {
    File(qaTrustDir, "res/raw").mkdirs()
    File(qaTrustDir, "res/xml").mkdirs()
    file(qaTrustedCa).copyTo(File(qaTrustDir, "res/raw/qa_trusted_ca.pem"), overwrite = true)
    File(qaTrustDir, "res/xml/qa_network_security_config.xml").writeText(
        """<?xml version="1.0" encoding="utf-8"?>
        |<network-security-config>
        |    <base-config cleartextTrafficPermitted="false">
        |        <trust-anchors>
        |            <certificates src="system" />
        |            <certificates src="@raw/qa_trusted_ca" />
        |        </trust-anchors>
        |    </base-config>
        |</network-security-config>
        |""".trimMargin(),
    )
    File(qaTrustDir, "AndroidManifest.xml").writeText(
        """<?xml version="1.0" encoding="utf-8"?>
        |<manifest xmlns:android="http://schemas.android.com/apk/res/android">
        |    <application android:networkSecurityConfig="@xml/qa_network_security_config" />
        |</manifest>
        |""".trimMargin(),
    )
}

// Google Sign-In uses the WEB client id (Credential Manager mints a token
// whose `aud` is that id). Deliberately NOT `require`d: an unset value hides
// the Google button at runtime rather than breaking every build that has not
// been given OAuth credentials.
val googleWebClientId: String = (project.findProperty("POMP_GOOGLE_WEB_CLIENT_ID") as String?)
    ?.trim()
    .orEmpty()

// Firebase is optional. Builds without these public app identifiers still
// support the 15-minute payment-status fallback and never initialize FCM.
fun firebaseOption(name: String): String =
    ((project.findProperty(name) as String?) ?: System.getenv(name)).orEmpty().trim()

fun buildString(value: String): String = "\"${value.replace("\\", "\\\\").replace("\"", "\\\"")}\""

android {
    namespace = "com.pomp.hskai"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.pomp.hskai"
        minSdk = 26
        targetSdk = 36
        versionCode = appVersionCode
        versionName = appVersionName

        // Produces `hsk-ai-<versionName>-<versionCode>-<flavour>-<buildType>.apk`.
        // `AndroidReleaseService.parse_artifact_name` reads exactly that shape,
        // which is also how the bot refuses to hand out a `play` or `debug`
        // build: either one installs cleanly and then strands the learner, the
        // first with no way to pay and the second with an application id that
        // no real release can ever update.
        setProperty("archivesBaseName", "hsk-ai-$appVersionName-$appVersionCode")

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

        buildConfigField("String", "API_ORIGIN", "\"$apiOrigin\"")
        buildConfigField("String", "AUDIO_CDN_ORIGIN", buildString(audioCdnOrigin))
        buildConfigField("String", "DEEP_LINK_SCHEME", "\"pomp-hsk-ai\"")
        buildConfigField("boolean", "QA_BUILD", "false")
        manifestPlaceholders["pompDeepLinkScheme"] = "pomp-hsk-ai"
        manifestPlaceholders["pompApplicationLabel"] = "@string/app_name"
        buildConfigField("String", "GOOGLE_WEB_CLIENT_ID", "\"$googleWebClientId\"")
        buildConfigField("String", "FIREBASE_APP_ID", buildString(firebaseOption("POMP_FIREBASE_APP_ID")))
        buildConfigField("String", "FIREBASE_SENDER_ID", buildString(firebaseOption("POMP_FIREBASE_SENDER_ID")))
        buildConfigField("String", "FIREBASE_PROJECT_ID", buildString(firebaseOption("POMP_FIREBASE_PROJECT_ID")))
        buildConfigField("String", "FIREBASE_API_KEY", buildString(firebaseOption("POMP_FIREBASE_API_KEY")))

        androidResources.localeFilters += listOf("uz", "ru", "tg")
    }

    // The in-app picker follows the account, independently of the device's
    // languages. Play must install every supported translation up front;
    // otherwise a missing language split falls back to the default Uzbek UI.
    bundle {
        language {
            enableSplit = false
        }
    }

    // The two distribution channels differ in exactly one thing: whether the
    // app may point the learner at a checkout outside the app. Google Play
    // forbids that, so the `play` build must not even CONTAIN the wording —
    // hence a source set per flavour rather than a runtime `if`.
    //
    // `play`   -> Google Play. Reads limit/subscription status only.
    // `direct` -> APK, website and Telegram channels. Keeps the existing flow.
    flavorDimensions += "distribution"

    productFlavors {
        create("play") {
            dimension = "distribution"
            buildConfigField("boolean", "EXTERNAL_CHECKOUT_ENABLED", "false")
            // The server decides which ad types this channel may receive.
            buildConfigField("String", "DISTRIBUTION_CHANNEL", "\"play\"")
        }
        create("direct") {
            dimension = "distribution"
            buildConfigField("boolean", "EXTERNAL_CHECKOUT_ENABLED", "true")
            buildConfigField("String", "DISTRIBUTION_CHANNEL", "\"direct\"")
        }
    }

    if (hasReleaseSigning) {
        signingConfigs {
            create("release") {
                storeFile = file(releaseStoreFile!!)
                storePassword = releaseStorePassword
                keyAlias = releaseKeyAlias
                keyPassword = releaseKeyPassword
            }
        }
    }

    buildTypes {
        debug {
            applicationIdSuffix = if (qaBuild) ".qa" else ".debug"
            versionNameSuffix = if (qaBuild) "-qa" else "-debug"
            isMinifyEnabled = false
            if (qaBuild) {
                buildConfigField("String", "API_ORIGIN", buildString(qaApiOrigin))
                buildConfigField("String", "DEEP_LINK_SCHEME", "\"pomp-hsk-ai-qa\"")
                buildConfigField("boolean", "QA_BUILD", "true")
                manifestPlaceholders["pompDeepLinkScheme"] = "pomp-hsk-ai-qa"
                resValue("string", "qa_app_name", "HSK AI QA")
                manifestPlaceholders["pompApplicationLabel"] = "@string/qa_app_name"
                // Never register this separate test package in production FCM.
                listOf("FIREBASE_APP_ID", "FIREBASE_SENDER_ID", "FIREBASE_PROJECT_ID", "FIREBASE_API_KEY")
                    .forEach { buildConfigField("String", it, "\"\"") }
            }
        }
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro",
            )
            if (hasReleaseSigning) {
                signingConfig = signingConfigs.getByName("release")
            }
        }
        if (qaReleaseBuild) {
            create("qaRelease") {
                initWith(getByName("release"))
                matchingFallbacks += "release"
                applicationIdSuffix = ".qa"
                versionNameSuffix = "-qa"
                isDebuggable = false
                // Preserve the separate runner's shared ABI and test entry
                // points; normal release rules stay intact.
                proguardFile("qa-host-proguard-rules.pro")
                testProguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"),
                    "qa-test-proguard-rules.pro")
                buildConfigField("String", "API_ORIGIN", buildString(qaApiOrigin))
                buildConfigField("String", "DEEP_LINK_SCHEME", "\"pomp-hsk-ai-qa\"")
                buildConfigField("boolean", "QA_BUILD", "true")
                manifestPlaceholders["pompDeepLinkScheme"] = "pomp-hsk-ai-qa"
                resValue("string", "qa_app_name", "HSK AI QA")
                manifestPlaceholders["pompApplicationLabel"] = "@string/qa_app_name"
                (listOf("FIREBASE_APP_ID", "FIREBASE_SENDER_ID", "FIREBASE_PROJECT_ID", "FIREBASE_API_KEY") +
                    "GOOGLE_WEB_CLIENT_ID").forEach { buildConfigField("String", it, "\"\"") }
            }
        }
    }

    if (qaReleaseBuild) testBuildType = "qaRelease"
    // Only QA variants exist when this is set (see qaTrustedCa above).
    if (qaTrustedCa.isNotEmpty()) sourceSets.getByName("main").res.srcDir(File(qaTrustDir, "res"))

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlin {
        compilerOptions {
            jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
        }
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    packaging {
        resources {
            excludes += "/META-INF/{AL2.0,LGPL2.1}"
        }
    }

    testOptions {
        unitTests {
            isReturnDefaultValues = true
        }
    }

    lint {
        warningsAsErrors = false
        abortOnError = true
        disable += "GradleDependency"
    }
}

androidComponents {
    beforeVariants(selector().withBuildType("release")) {
        // A QA invocation cannot accidentally produce a production release.
        if (qaBuild) it.enable = false
    }
    onVariants { variant ->
        if (qaTrustedCa.isNotEmpty()) {
            variant.sources.manifests.addStaticManifestFile(File(qaTrustDir, "AndroidManifest.xml").path)
        }
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.activity.compose)

    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.extended)
    debugImplementation(libs.androidx.compose.ui.tooling)
    debugImplementation(libs.androidx.compose.ui.test.manifest)

    implementation(libs.androidx.navigation.compose)
    implementation(libs.androidx.credentials)
    implementation(libs.androidx.credentials.play.services.auth)
    implementation(libs.google.identity.googleid)
    implementation(libs.androidx.browser)
    implementation(platform(libs.firebase.bom))
    implementation(libs.firebase.messaging)

    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.kotlinx.serialization.json)

    implementation(libs.okhttp)
    implementation(libs.retrofit)
    implementation(libs.retrofit.kotlinx.serialization)
    debugImplementation(libs.okhttp.logging)

    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)

    implementation(libs.androidx.datastore.preferences)

    // Ad creatives: photos through Coil, videos through Media3. Both fetch
    // outside the Retrofit stack, so `MediaUrl` is what keeps them on our
    // own origin. `media3-ui` carries PlayerView, which handles the video's
    // aspect ratio; drawing onto a bare SurfaceView would stretch it.
    implementation(libs.coil.compose)
    implementation(libs.androidx.media3.exoplayer)
    implementation(libs.androidx.media3.ui)
    implementation(libs.androidx.work.runtime.ktx)
    // Only Play may request Google Play's Immediate In-App Update flow.
    add("playImplementation", libs.google.play.appupdate)

    implementation(libs.androidx.glance.appwidget)
    implementation(libs.androidx.glance.material3)

    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)
    testImplementation(libs.turbine)

    androidTestImplementation(libs.androidx.test.junit)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
}
