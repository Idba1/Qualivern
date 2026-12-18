import java.security.cert.CertificateFactory

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

android {
    namespace = "com.qualivern.app"
    compileSdk = 36
    buildToolsVersion = "36.0.0"

    defaultConfig {
        applicationId = "com.qualivern.app"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "0.1.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    buildFeatures {
        compose = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

kotlin {
    jvmToolchain(17)
}

dependencyLocking {
    lockAllConfigurations()
}

dependencies {
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.material3)
    implementation(libs.activity.compose)
    implementation(libs.lifecycle.runtime.compose)
    implementation(libs.lifecycle.viewmodel.compose)
    implementation(libs.navigation3.ui)
    implementation(libs.datastore.preferences)

    implementation(platform(libs.okhttp.bom))
    implementation(libs.okhttp.client)
    implementation(libs.retrofit.core)
    implementation(libs.retrofit.serialization)
    implementation(libs.serialization.json)

    testImplementation(libs.junit)
    testImplementation(libs.coroutines.test)
    testImplementation(platform(libs.okhttp.bom))
    testImplementation(libs.okhttp.mockwebserver)
    androidTestImplementation(platform(libs.compose.bom))
    androidTestImplementation(libs.compose.test.junit)
    androidTestImplementation(libs.androidx.junit)
    androidTestImplementation(libs.androidx.runner)
    debugImplementation(libs.compose.test.manifest)
}

// Only debug APKs can opt in to the local HTTPS certificate. Copy its public
// DER bytes, never the PEM source or any other file in the TLS directory.
abstract class LocalNetworkResources : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val certificate: ConfigurableFileCollection

    @get:OutputDirectory
    abstract val resources: DirectoryProperty

    @TaskAction
    fun generate() {
        val res = resources.get().asFile
        val der = res.resolve("raw/localhost.der")
        val cert = certificate.singleFile
        val anchors = if (cert.isFile) {
            val publicCert = cert.inputStream().use {
                CertificateFactory.getInstance("X.509").generateCertificate(it)
            }
            der.parentFile.mkdirs()
            der.writeBytes(publicCert.encoded)
            """<domain-config>
                <domain includeSubdomains="false">localhost</domain>
                <trust-anchors><certificates src="@raw/localhost"/></trust-anchors>
            </domain-config>"""
        } else {
            der.delete()
            ""
        }
        res.resolve("xml").mkdirs()
        res.resolve("xml/debug_network.xml").writeText(
            """<network-security-config>
                <base-config cleartextTrafficPermitted="false" />
                $anchors
            </network-security-config>"""
        )
    }
}

androidComponents.onVariants(androidComponents.selector().withBuildType("debug")) { variant ->
    val resources = tasks.register<LocalNetworkResources>("generateDebugNetworkResources") {
        certificate.from(rootProject.file("../../.local/tls/localhost.crt"))
    }
    variant.sources.res?.addGeneratedSourceDirectory(resources, LocalNetworkResources::resources)
}
