// A host for UiAutomator lab tests (NXT-001 3.6). Its instrumentation runs in
// this tiny app's own process, so the HSK AI process can be killed and
// relaunched underneath it. Included only with -PPOMP_LAB_TESTS=1.
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
}

android {
    namespace = "com.pomp.hskai.lab"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.pomp.hskai.lab"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "lab"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlin {
        compilerOptions {
            jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
        }
    }
}

dependencies {
    androidTestImplementation(libs.androidx.test.junit)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.uiautomator)
}
