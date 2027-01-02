import java.io.File

plugins { id("com.android.application") }
val signingNames = listOf("RUSAAI_KEYSTORE", "RUSAAI_STORE_PASSWORD", "RUSAAI_KEY_ALIAS", "RUSAAI_KEY_PASSWORD", "RUSAAI_RELEASE_CERT_SHA256")
val splitModel = providers.gradleProperty("rusaaiModelTrial").orNull == "true"
val uiEmulator = providers.gradleProperty("rusaaiUiEmulator").orNull == "true"
val releaseSigningReady = signingNames.all { !System.getenv(it).isNullOrBlank() }
// An isolated, disposable Core trial, never a substitute for an owner-signed update.
val trial = providers.gradleProperty("rusaaiTrial").orNull
require(trial == null || (trial in setOf("seed", "candidate") && !uiEmulator))
require(!splitModel || trial == null)
android {
    namespace = "id.rusaai.ondevice"
    compileSdk = 35
    testOptions.unitTests.isIncludeAndroidResources = true
    buildToolsVersion = "35.0.0"
    defaultConfig {
        applicationId = "id.rusaai.ondevice.bisnis.rc160i1"
        minSdk = 26
        targetSdk = 35
        versionCode = 85
        versionName = "3.61-bisnis-rc9.1"
        manifestPlaceholders["appLabel"] = "RusaAi UI Baru"
        if (trial != null) {
            applicationId = "id.rusaai.ondevice.trial361"
            versionCode = if (trial == "seed") 75 else 76
            versionName = if (trial == "seed") "3.61-trial-seed" else "3.61-core-trial"
            manifestPlaceholders["appLabel"] = "RusaAi Uji 3.61"
        }
        if (splitModel) {
            applicationId = "id.rusaai.ondevice.modeltrial01"
            manifestPlaceholders["appLabel"] = "RusaAi Utama Uji"
            versionCode = 87
            versionName = "3.61-model-trial.2"
        }
        ndk { abiFilters += if (uiEmulator) "x86_64" else "arm64-v8a" }
    }
    if (splitModel) {
        sourceSets.getByName("debug").res.srcDir("src/modelTrial/res")
        androidResources.ignoreAssetsPattern = "!.svn:!.git:.*:*.task:*.gguf:*.tflite"
    }
    if (trial != null) sourceSets.getByName("debug").res.srcDir("src/trial/res")
    signingConfigs {
        if (releaseSigningReady) create("ownerRelease") {
            storeFile = file(System.getenv("RUSAAI_KEYSTORE"))
            storePassword = System.getenv("RUSAAI_STORE_PASSWORD")
            keyAlias = System.getenv("RUSAAI_KEY_ALIAS")
            keyPassword = System.getenv("RUSAAI_KEY_PASSWORD")
        }
    }
    buildTypes {
        debug { if (uiEmulator) versionNameSuffix = "-ui-test" }
        release {
            isMinifyEnabled = false
            if (releaseSigningReady) signingConfig = signingConfigs.getByName("ownerRelease")
        }
    }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    packaging { resources.excludes += "/META-INF/{AL2.0,LGPL2.1}"; jniLibs.useLegacyPackaging = false }
    androidResources { /* model compressed for the stand-alone RC; copied by AssetManager.open */ }
}
androidComponents {
    onVariants(selector().withBuildType("release")) { variant ->
        variant.outputs.forEach { output ->
            output.versionCode.set(85)
            output.versionName.set("3.61-bisnis-rc9.1")
        }
    }
    beforeVariants(selector().withBuildType("release")) {
        if (uiEmulator || splitModel) it.enable = false
        if (trial != null) it.enable = false
    }
}
dependencies {
    implementation("com.tom-roush:pdfbox-android:2.0.27.0")
    implementation("org.jsoup:jsoup:1.18.3")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.14.1")
    implementation("com.google.mediapipe:tasks-genai:0.10.29")
    implementation("com.google.mediapipe:tasks-core:0.10.29")
}


val verifyProductionAssets by tasks.registering(Exec::class) {
    workingDir(rootProject.projectDir)
    commandLine("bash", "test/run-jvm.sh", "--verify-assets")
}
val verifyReleaseSigning by tasks.registering(Exec::class) {
    workingDir(rootProject.projectDir)
    commandLine("bash", "test/verify-signing.sh")
}
tasks.matching { it.name == "preReleaseBuild" }.configureEach {
    dependsOn(verifyProductionAssets, verifyReleaseSigning)
}

// Explicit owner-side upgrade gate. No upload, no installation and no fallback to debug.
if (!splitModel && !uiEmulator && trial == null) {
    tasks.register<Exec>("verifyReleaseUpgrade") {
        dependsOn("assembleRelease")
        workingDir(rootProject.projectDir)
        val apk = layout.buildDirectory.file("outputs/apk/release/app-release.apk")
        doFirst {
            val previous = requireNotNull(System.getenv("RUSAAI_PREVIOUS_APK"))
            require(File(previous).isAbsolute && File(previous).isFile)
            val cert = requireNotNull(System.getenv("RUSAAI_RELEASE_CERT_SHA256"))
            val sdk = requireNotNull(System.getenv("ANDROID_HOME"))
            commandLine("python3", "test/upgrade_guard.py", previous, apk.get().asFile.absolutePath,
                "--build-tools", "$sdk/build-tools/35.0.0", "--pinned-cert", cert)
        }
    }
}
