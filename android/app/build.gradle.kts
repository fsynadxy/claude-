import java.net.URI
import java.security.MessageDigest

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// Shown version; CI reads it for the APK name and the release tag.
val appVersion = "1.7.0.3"
// CI run number becomes the version code, so each new APK installs over the previous one.
val buildNumber = System.getenv("GITHUB_RUN_NUMBER")?.toIntOrNull() ?: 1

// ---------------------------------------------------------------- offline TTS (sherpa-onnx + piper voice)
// Large binaries are downloaded at build time (checksum-pinned) instead of being committed.
val ttsCache = rootProject.file(".cache")
val sherpaVersion = "1.13.8"
val sherpaAar = File(ttsCache, "sherpa-onnx-$sherpaVersion.aar")
val voiceArchive = File(ttsCache, "vits-piper-zh_CN-huayan-medium.tar.bz2")
val ttsAssets = layout.buildDirectory.dir("generated/ttsAssets").get().asFile

fun sha256(f: File): String = MessageDigest.getInstance("SHA-256").digest(f.readBytes()).joinToString("") { "%02x".format(it) }

fun fetch(url: String, dest: File, sha: String) {
    if (dest.exists() && sha256(dest) == sha) return
    dest.parentFile.mkdirs()
    logger.lifecycle("Downloading $url")
    URI(url).toURL().openStream().use { input -> dest.outputStream().use { input.copyTo(it) } }
    check(sha256(dest) == sha) { "Checksum mismatch for ${dest.name}" }
}

fetch(
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/v$sherpaVersion/sherpa-onnx-$sherpaVersion.aar",
    sherpaAar, "633c24321e06b1fe79feafa03ea16cbc0f8a286641e2da3559bac91bdb13bd96",
)
fetch(
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-piper-zh_CN-huayan-medium.tar.bz2",
    voiceArchive, "dbdfec42b91d9cee31cce9ff4b3e9c305eb6fbf60546d071f7e46273554cce6b",
)
// Keep only what Chinese + English need: the model, tokens and espeak-ng data without other languages' dictionaries.
val voiceDir = File(ttsAssets, "tts")
if (!File(voiceDir, "model.onnx").exists()) {
    copy {
        from(tarTree(resources.bzip2(voiceArchive)))
        include("*/zh_CN-huayan-medium.onnx", "*/tokens.txt", "*/espeak-ng-data/**")
        exclude { it.name.endsWith("_dict") && it.name != "cmn_dict" && it.name != "en_dict" }
        eachFile {
            path = path.substringAfter('/')
            if (name == "zh_CN-huayan-medium.onnx") name = "model.onnx"
        }
        includeEmptyDirs = false
        into(voiceDir)
    }
}

android {
    namespace = "com.orangeflower.pet"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.orangeflower.pet"
        minSdk = 26
        targetSdk = 35
        versionCode = buildNumber
        versionName = appVersion
        ndk {
            // practically every phone in use is 64-bit ARM; keeps the speech engine small
            abiFilters += "arm64-v8a"
        }
    }

    sourceSets["main"].assets.srcDir(ttsAssets)

    packaging {
        // the JNI library only needs onnxruntime; the C/C++ API libraries are for other bindings
        jniLibs.excludes += listOf("**/libsherpa-onnx-c-api.so", "**/libsherpa-onnx-cxx-api.so")
    }

    androidResources {
        noCompress += listOf("onnx")
    }

    // A fixed, non-secret debug-style key (password "android") so CI builds can update each other.
    signingConfigs {
        create("shared") {
            storeFile = file("pet-debug.keystore")
            storePassword = "android"
            keyAlias = "androiddebugkey"
            keyPassword = "android"
            // Android doesn't need it above minSdk 24, but some installers look only for a v1 signature
            enableV1Signing = true
            enableV2Signing = true
        }
    }

    buildTypes {
        getByName("release") {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("shared")
        }
        getByName("debug") {
            signingConfig = signingConfigs.getByName("shared")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    testOptions {
        unitTests.isReturnDefaultValues = true
        unitTests.isIncludeAndroidResources = true
    }
}

// Robolectric's Android runtime, fetched by Gradle (cached like any dependency) and used offline in tests.
val robolectricRuntime: Configuration by configurations.creating
val robolectricDeps = layout.buildDirectory.dir("robolectric-deps")
val copyRobolectricRuntime by tasks.registering(Copy::class) {
    from(robolectricRuntime)
    into(robolectricDeps)
}
tasks.withType<Test>().configureEach {
    dependsOn(copyRobolectricRuntime)
    systemProperty("robolectric.offline", "true")
    systemProperty("robolectric.dependency.dir", robolectricDeps.get().asFile.absolutePath)
}

dependencies {
    robolectricRuntime("org.robolectric:android-all-instrumented:15-robolectric-12650502-i7")
    implementation(files(sherpaAar))
    // unpacks downloaded voice packs (.tar.bz2)
    implementation("org.apache.commons:commons-compress:1.27.1")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
    // real Bitmap / ContentResolver for the import tests
    testImplementation("org.robolectric:robolectric:4.14.1")
}
