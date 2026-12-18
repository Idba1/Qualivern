package com.qualivern.app

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.first
import kotlinx.serialization.json.Json
import java.io.IOException

interface AppearanceCache {
    suspend fun read(userId: String): Appearance?
    suspend fun store(userId: String, confirmed: Appearance)
}

private val Context.preferences by preferencesDataStore("appearance")

class LocalAppearance(private val context: Context) : AppearanceCache {
    private fun key(user: String) = stringPreferencesKey("profile.$user")

    override suspend fun read(userId: String): Appearance? {
        val json = try {
            context.preferences.data.first()[key(userId)]
        } catch (_: IOException) { null }
        return json?.let { runCatching { Json.decodeFromString<Appearance>(it) }.getOrNull() }
    }

    override suspend fun store(userId: String, confirmed: Appearance) {
        try {
            context.preferences.edit { it[key(userId)] = Json.encodeToString(confirmed) }
        } catch (_: IOException) {
            // The confirmed server version remains authoritative if local storage is full.
        }
    }
}
