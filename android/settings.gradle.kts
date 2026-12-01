pluginManagement {
    repositories {
        google {
            content {
                includeGroupByRegex("com\\.android.*")
                includeGroupByRegex("com\\.google.*")
                includeGroupByRegex("androidx.*")
            }
        }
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

rootProject.name = "PompHskAi"
include(":app")

// NXT-001 3.6: UiAutomator lab tests that kill, relaunch and take the network
// away from an installed QA build talking to a local backend. Opt-in only, so
// CI and release builds never configure it. See android/README.md, "Lab".
if (providers.gradleProperty("POMP_LAB_TESTS").orNull == "1") include(":lab")
