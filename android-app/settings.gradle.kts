pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "HapticGlove"

// core：純 Kotlin，放通知解析、提示狀態機、BLE 封包格式、模擬路線，不需 Android SDK 就能跑單元測試
include(":core")
// app：Android App 本體（通知監聽、BLE 連線、畫面）
include(":app")
