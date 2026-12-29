plugins { id("com.android.application") }
android {
    namespace = "id.rusaai.ondevice"
    compileSdk = 35
    defaultConfig {
        applicationId = "id.rusaai.ondevice"
        minSdk = 26
        targetSdk = 35
        versionCode = 53
        versionName = "3.41-ondevice"
        ndk { abiFilters += "arm64-v8a" }
    }
    buildTypes { release { isMinifyEnabled = false } }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    packaging { resources.excludes += "/META-INF/{AL2.0,LGPL2.1}"; jniLibs.useLegacyPackaging = true }
    androidResources { noCompress += "task" }
}
dependencies {
    implementation("com.google.mediapipe:tasks-genai:0.10.29")
}
