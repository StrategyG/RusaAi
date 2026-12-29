plugins { id("com.android.application") }
val signingNames = listOf("RUSAAI_KEYSTORE", "RUSAAI_STORE_PASSWORD", "RUSAAI_KEY_ALIAS", "RUSAAI_KEY_PASSWORD")
val releaseSigningReady = signingNames.all { !System.getenv(it).isNullOrBlank() }
android {
    namespace = "id.rusaai.ondevice"
    compileSdk = 35
    buildToolsVersion = "35.0.0"
    defaultConfig {
        applicationId = "id.rusaai.ondevice"
        minSdk = 26
        targetSdk = 35
        versionCode = 54
        versionName = "3.42-ondevice"
        ndk { abiFilters += "arm64-v8a" }
    }
    signingConfigs {
        if (releaseSigningReady) create("ownerRelease") {
            storeFile = file(System.getenv("RUSAAI_KEYSTORE"))
            storePassword = System.getenv("RUSAAI_STORE_PASSWORD")
            keyAlias = System.getenv("RUSAAI_KEY_ALIAS")
            keyPassword = System.getenv("RUSAAI_KEY_PASSWORD")
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            if (releaseSigningReady) signingConfig = signingConfigs.getByName("ownerRelease")
        }
    }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    packaging { resources.excludes += "/META-INF/{AL2.0,LGPL2.1}"; jniLibs.useLegacyPackaging = true }
    androidResources { noCompress += "task" }
}
dependencies {
    implementation("com.google.mediapipe:tasks-genai:0.10.29")
    implementation("com.google.mediapipe:tasks-core:0.10.29")
}


val verifyProductionAssets by tasks.registering(Exec::class) {
    workingDir(rootProject.projectDir)
    commandLine("bash", "test/run-jvm.sh", "--verify-assets")
}
val verifyReleaseSigning by tasks.registering {
    doLast {
        check(releaseSigningReady) { "BLOCKED: owner release signing configuration required (never commit secrets)" }
        check(file(System.getenv("RUSAAI_KEYSTORE")).isFile) { "BLOCKED: owner release keystore missing" }
    }
}
tasks.matching { it.name == "preReleaseBuild" }.configureEach {
    dependsOn(verifyProductionAssets, verifyReleaseSigning)
}
